"""Batch orchestration, resume logic, and retry policy for WOS exports."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .errors import BrowserCrashError, ChunkExportError, DownloadTimeoutError, WosExportError
from .identity import compute_query_fingerprint
from .logging_setup import get_logger
from .models import DownloadRecord, ExportChunk, Manifest
from .page import (
    WosResultsPage,
    count_plain_text_records,
    is_browser_crash,
    write_fallback_log,
    write_unresolved_log,
)
from .planning import plan_chunks, split_chunk

logger = get_logger()


def run_export(
    *,
    url: str,
    start: int,
    chunk_size: int,
    output_dir: Path,
    profile_dir: Path | None,
    selectors: Mapping[str, str],
    headless: bool,
    delay_seconds: float,
    record_content: str,
    fallback_min_chunk_size: int,
    download_timeout_seconds: float = 60,
    dry_run: bool = False,
    fail_on_unresolved: bool = True,
    max_consecutive_failures: int = 3,
    query_fingerprint: str | None = None,
) -> None:
    """Export a result set in chunks, resuming from a query-bound manifest."""
    if max_consecutive_failures < 1:
        raise WosExportError("max_consecutive_failures 必须大于或等于 1。")

    fingerprint = query_fingerprint or compute_query_fingerprint(url, record_content)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = Manifest(output_dir / "manifest.json")
    manifest.check_identity(fingerprint, record_content)

    fallback_log = output_dir / "fallback-log.jsonl"
    unresolved_log = output_dir / "unresolved-log.jsonl"

    with sync_playwright() as playwright:
        if profile_dir is None:
            browser = playwright.chromium.launch(headless=headless)
            context = browser.new_context(accept_downloads=True)
        else:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=headless,
                accept_downloads=True,
            )
        try:
            page = context.new_page()
            results = WosResultsPage(page, selectors, allow_manual_cookie_action=not headless)
            results.open(url)
            logger.info("查询指纹：%s", fingerprint)
            try:
                total_records = results.total_record_count()
            except BrowserCrashError:
                raise
            except WosExportError:
                if headless:
                    raise
                print(
                    "未读取到结果总数。请在已打开的浏览器中完成登录并停留在结果页，"
                    "然后按 Enter 继续。"
                )
                input()
                total_records = results.total_record_count()
            if start > total_records:
                raise WosExportError(f"起始记录 {start} 超出当前结果总数 {total_records}。")

            chunks = list(plan_chunks(start, total_records, chunk_size))
            logger.info("检测到当前结果总数：%d 条。", total_records)
            logger.info(
                "计划处理 %d 个批次，记录范围 %d-%d。", len(chunks), chunks[0].start, chunks[-1].end
            )
            if dry_run:
                logger.info("dry-run 模式：只读取总数，不执行下载。")
                return

            pending_chunks = deque(chunks)
            unresolved_chunks: list[ExportChunk] = []
            consecutive_failures = 0
            timeout_retries: dict[ExportChunk, int] = {}

            def verify_record(record: DownloadRecord) -> bool:
                path = output_dir / record.filename
                try:
                    actual_count = count_plain_text_records(path)
                except WosExportError as exc:
                    logger.warning("已完成文件不可读，将重新导出：%s（%s）", record.filename, exc)
                    return False
                expected_count = record.end - record.start + 1
                if actual_count != expected_count:
                    logger.warning(
                        "已完成文件记录数不符，将重新导出：%s（预期 %d，实际 %d）",
                        record.filename,
                        expected_count,
                        actual_count,
                    )
                    return False
                return True

            def handle_failure(chunk: ExportChunk, exc: Exception) -> None:
                nonlocal consecutive_failures
                consecutive_failures += 1
                if consecutive_failures >= max_consecutive_failures:
                    raise WosExportError(
                        f"连续 {consecutive_failures} 个分块导出失败，已停止以避免无限重试。"
                        f"最后错误：{exc}"
                    ) from exc
                results.dismiss_export_overlay()
                if chunk.count <= fallback_min_chunk_size:
                    write_unresolved_log(unresolved_log, chunk, exc)
                    unresolved_chunks.append(chunk)
                    logger.warning(
                        "分块 %d-%d 导出失败且无法继续拆分；已记录为待重试范围，继续处理其余文献。",
                        chunk.start,
                        chunk.end,
                    )
                    return
                child_chunks = split_chunk(chunk, fallback_min_chunk_size)
                write_fallback_log(fallback_log, chunk, child_chunks, exc)
                logger.warning(
                    "分块 %d-%d 失败，自动改为 %d-%d 与 %d-%d 重试。",
                    chunk.start,
                    chunk.end,
                    child_chunks[0].start,
                    child_chunks[0].end,
                    child_chunks[1].start,
                    child_chunks[1].end,
                )
                pending_chunks.extendleft(reversed(child_chunks))

            while pending_chunks:
                chunk = pending_chunks.popleft()
                missing_chunks = manifest.uncovered_chunks(chunk)
                if not missing_chunks:
                    invalid_records = [
                        record
                        for record in manifest.covered_records(chunk)
                        if not verify_record(record)
                    ]
                    if invalid_records:
                        for record in invalid_records:
                            manifest.remove(record)
                        logger.warning(
                            "已移除 %d 条失效清单记录，重新规划导出范围。", len(invalid_records)
                        )
                        consecutive_failures = 0
                        missing_chunks = manifest.uncovered_chunks(chunk)
                    else:
                        logger.info("已验证并跳过：%d-%d", chunk.start, chunk.end)
                        continue

                if len(missing_chunks) != 1 or missing_chunks[0] != chunk:
                    logger.info(
                        "续传缺失范围：%s",
                        ", ".join(f"{item.start}-{item.end}" for item in missing_chunks),
                    )
                    pending_chunks.extendleft(reversed(missing_chunks))
                    continue

                completed_record = manifest.get(chunk)
                if completed_record is not None:
                    if verify_record(completed_record):
                        logger.info(
                            "已验证并跳过：%d-%d（%d 条）",
                            chunk.start,
                            chunk.end,
                            completed_record.record_count or chunk.count,
                        )
                        consecutive_failures = 0
                        continue
                    manifest.remove(completed_record)
                    missing_chunks = [chunk]

                filename = f"wos_{chunk.start:06d}-{chunk.end:06d}.txt"
                logger.info("导出：%d-%d", chunk.start, chunk.end)
                try:
                    actual_count = results.export_chunk(
                        chunk, output_dir / filename, record_content, download_timeout_seconds
                    )
                except BrowserCrashError as exc:
                    raise WosExportError(f"浏览器进程已崩溃，停止运行：{exc}") from exc
                except DownloadTimeoutError as exc:
                    attempts = timeout_retries.get(chunk, 0)
                    if attempts < 1:
                        timeout_retries[chunk] = attempts + 1
                        results.dismiss_export_overlay()
                        logger.warning("下载超时，原范围重试一次：%d-%d", chunk.start, chunk.end)
                        pending_chunks.appendleft(chunk)
                        continue
                    handle_failure(chunk, exc)
                    continue
                except ChunkExportError as exc:
                    if is_browser_crash(exc):
                        raise WosExportError(f"浏览器进程已崩溃，停止运行：{exc}") from exc
                    handle_failure(chunk, exc)
                    continue
                except (WosExportError, PlaywrightError) as exc:
                    results.dismiss_export_overlay()
                    raise WosExportError(
                        f"记录 {chunk.start}-{chunk.end} 导出时发生页面交互错误；"
                        f"未进行分块重试：{exc}"
                    ) from exc

                manifest.add(
                    chunk,
                    filename,
                    actual_count,
                    fingerprint=fingerprint,
                    record_content=record_content,
                )
                consecutive_failures = 0
                logger.info("已保存并校验：%s（%d 条）", filename, actual_count)
                if delay_seconds > 0:
                    logger.info("等待 %g 秒后继续下一批……", delay_seconds)
                    page.wait_for_timeout(delay_seconds * 1_000)
        finally:
            context.close()

    if unresolved_chunks:
        ranges = ", ".join(f"{chunk.start}-{chunk.end}" for chunk in unresolved_chunks)
        message = (
            f"仍有 {len(unresolved_chunks)} 个待重试范围：{ranges}。"
            f"详见 {unresolved_log.name}；重新运行会仅补导缺失范围。"
        )
        if fail_on_unresolved:
            raise WosExportError(message)
        logger.warning(message)
