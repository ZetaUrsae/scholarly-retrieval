"""Browser interaction layer for Web of Science result pages."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from .errors import BrowserCrashError, ChunkExportError, DownloadTimeoutError, WosExportError
from .models import ExportChunk

DEFAULT_SELECTORS: dict[str, str] = {
    "export_menu": "#export-trigger-btn",
    "plain_text_format": "#exportToFieldTaggedButton",
    "range_option": "#radio3-input || input[name='outputMethodType'][value='fromRange']",
    "range_start_input": (
        "input[name='markFrom'] || input[aria-label='Input starting record range']"
    ),
    "range_end_input": "input[name='markTo'] || input[aria-label*='Input ending record range']",
    "total_records_label": "label",
    "record_content_dropdown": "button.dropdown[role='combobox'] || button[role='combobox']",
    "record_content_option": "[role='option'][data-ta='{label}']",
    "custom_content_option": "#option-customFieldSelection",
    "export_submit": "#exportButton",
}

RECORD_CONTENT_OPTIONS = {
    "author-title-source": "Author, Title, Source",
    "author-title-source-abstract": "Author, Title, Source, Abstract",
    "full-record": "Full Record",
    "full-record-and-cited-references": "Full Record and Cited References",
    "custom-selection": "Custom selection (10)",
}

TOTAL_RECORDS_PATTERN = re.compile(r"\d[\d,]*\s*/\s*(?P<total>\d[\d,]*)")

CRASH_MARKERS = (
    "Target crashed",
    "Target closed",
    "Target page, context or browser has been closed",
    "Browser has been closed",
)


def is_browser_crash(exc: BaseException) -> bool:
    """Recognise Playwright errors that mean the browser can no longer be used."""
    text = str(exc)
    return any(marker in text for marker in CRASH_MARKERS)


def parse_total_record_count(text: str) -> int | None:
    """Extract the total from WOS selection text such as ``0/14,927``."""
    match = TOTAL_RECORDS_PATTERN.search(text)
    return int(match.group("total").replace(",", "")) if match else None


def count_plain_text_records(path: Path) -> int:
    """Count WOS field-tagged records, each of which begins with a ``PT`` line."""
    try:
        with path.open(encoding="utf-8", errors="replace") as export_file:
            return sum(1 for line in export_file if line.startswith("PT "))
    except OSError as exc:
        raise WosExportError(f"无法读取已下载的文件：{path}") from exc


def write_fallback_log(
    path: Path,
    failed_chunk: ExportChunk,
    child_chunks: tuple[ExportChunk, ExportChunk],
    error: Exception,
) -> None:
    """Append a durable record of an automatic reduced-size retry."""
    entry = {
        "failed_range": {"start": failed_chunk.start, "end": failed_chunk.end},
        "retry_ranges": [{"start": chunk.start, "end": chunk.end} for chunk in child_chunks],
        "error": str(error),
    }
    with path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def write_unresolved_log(path: Path, chunk: ExportChunk, error: Exception) -> None:
    """Record a singleton WOS failure that must be retried in a later run."""
    entry = {
        "unresolved_range": {"start": chunk.start, "end": chunk.end},
        "error": str(error),
    }
    with path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_selectors(path: Path | None) -> dict[str, str]:
    """Load selector overrides, rejecting unknown keys and empty values."""
    selectors = DEFAULT_SELECTORS.copy()
    if path is None:
        return selectors
    try:
        supplied: Mapping[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise WosExportError(f"无法读取选择器文件：{path}") from exc
    except json.JSONDecodeError as exc:
        raise WosExportError(f"选择器 JSON 格式错误：{path}") from exc

    unknown = set(supplied) - set(selectors)
    if unknown:
        raise WosExportError(f"选择器文件包含未知键：{', '.join(sorted(unknown))}")
    if not all(isinstance(value, str) and value.strip() for value in supplied.values()):
        raise WosExportError("选择器值必须是非空字符串。")
    selectors.update(supplied)
    return selectors


class WosResultsPage:
    """Wrap a Playwright page with the WOS export workflow."""

    def __init__(
        self, page: Page, selectors: Mapping[str, str], *, allow_manual_cookie_action: bool = False
    ) -> None:
        self.page = page
        self.selectors = selectors
        self.allow_manual_cookie_action = allow_manual_cookie_action

    def open(self, url: str) -> None:
        try:
            self.page.goto(url, wait_until="domcontentloaded")
            self.page.wait_for_timeout(1000)
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            raise WosExportError(f"打开 WOS 结果页失败：{exc}") from exc
        self.dismiss_cookie_banner()

    def dismiss_cookie_banner(self) -> None:
        """Close OneTrust dialogs via their close control without changing preferences."""
        close_selectors = (
            "#close-pc-btn-handler",
            "#onetrust-pc-sdk button[aria-label='Close']",
            "#onetrust-pc-sdk .onetrust-close-btn-handler",
            "#onetrust-banner-sdk button[aria-label='Close']",
            "#onetrust-banner-sdk .onetrust-close-btn-handler",
        )
        for selector in close_selectors:
            close_button = self.page.locator(selector).first
            try:
                if close_button.count() and close_button.is_visible():
                    close_button.click(timeout=2_000, force=True)
                    self.page.wait_for_timeout(500)
            except PlaywrightError as exc:
                if is_browser_crash(exc):
                    raise BrowserCrashError(str(exc)) from exc
                # Try the next known close control; never accept consent implicitly.
                continue

        for _ in range(8):
            if not self._cookie_overlay_visible():
                return
            self.page.wait_for_timeout(250)
        if self.allow_manual_cookie_action:
            print(
                "检测到 WOS Cookie 弹层。请在打开的浏览器中自行关闭弹层或设置 Cookie 偏好；"
                "完成后回到终端按 Enter 继续。"
            )
            input()
            for _ in range(40):
                if not self._cookie_overlay_visible():
                    return
                self.page.wait_for_timeout(250)
        raise WosExportError(
            "WOS 的 OneTrust Cookie 弹层仍在阻挡页面。"
            "请在浏览器中关闭弹层或选择 Cookie 设置后重试；"
            "程序不会替你接受 Cookie。"
        )

    def _cookie_overlay_visible(self) -> bool:
        for selector in (".onetrust-pc-dark-filter", "#onetrust-banner-sdk", "#onetrust-pc-sdk"):
            try:
                elements = self.page.locator(selector).all()
            except PlaywrightError as exc:
                if is_browser_crash(exc):
                    raise BrowserCrashError(str(exc)) from exc
                raise
            for element in elements:
                if element.is_visible():
                    return True
        return False

    def total_record_count(self) -> int:
        """Read the total result count displayed beside the select-all checkbox."""
        try:
            for _ in range(12):
                for label in self.page.locator(self.selectors["total_records_label"]).all():
                    total = parse_total_record_count(label.inner_text())
                    if total is not None:
                        return total
                self.page.wait_for_timeout(1000)
            total = parse_total_record_count(self.page.locator("body").inner_text())
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            raise WosExportError(f"读取 WOS 结果页失败：{exc}") from exc
        if total is not None:
            return total
        raise WosExportError("未能从 WOS 结果页读取文献总数。请检查结果页是否已加载。")

    def export_chunk(
        self, chunk: ExportChunk, target: Path, record_content: str, download_timeout_seconds: float
    ) -> int:
        """Open the export dialog, request plain text, and validate the saved file."""
        self.dismiss_cookie_banner()
        self._click("export_menu")
        self._click("plain_text_format")
        self._click("range_option")
        self._fill("range_start_input", str(chunk.start))
        self._fill("range_end_input", str(chunk.end))
        self._click("record_content_dropdown")
        if record_content == "custom-selection":
            self._click_locator(self._visible_locator("custom_content_option"))
        else:
            content_label = RECORD_CONTENT_OPTIONS[record_content]
            selector = self.selectors["record_content_option"].format(label=content_label)
            self._click_locator(self._visible_locator_value(selector, "record_content_option"))

        try:
            with self.page.expect_download(
                timeout=int(download_timeout_seconds * 1_000)
            ) as download_info:
                try:
                    self._click_locator(self._visible_locator("export_submit"), no_wait_after=True)
                except PlaywrightError as exc:
                    if is_browser_crash(exc):
                        raise BrowserCrashError(str(exc)) from exc
                    raise WosExportError(
                        "点击 WOS 导出按钮失败；这是页面交互问题，不会通过拆分记录范围重试。"
                    ) from exc
            download = download_info.value
            target.parent.mkdir(parents=True, exist_ok=True)
            download.save_as(target)
            actual_count = count_plain_text_records(target)
            if actual_count != chunk.count:
                raise ChunkExportError(
                    f"下载文件记录数不匹配：预期 {chunk.count} 条，"
                    f"实际 {actual_count} 条（{target.name}）。"
                )
            return actual_count
        except PlaywrightTimeoutError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            raise DownloadTimeoutError(
                "等待下载超时。请检查导出对话框、所选格式以及网站是否提示限制。"
            ) from exc
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            raise WosExportError(f"下载过程中发生页面错误：{exc}") from exc

    def _candidates(self, name: str) -> list[str]:
        return [part.strip() for part in self.selectors[name].split("||") if part.strip()]

    def _visible_locator(self, name: str, timeout: int = 8_000) -> Locator:
        return self._visible_locator_value(self.selectors[name], name, timeout)

    def _visible_locator_value(
        self, selector_value: str, name: str, timeout: int = 8_000
    ) -> Locator:
        last_error: Exception | None = None
        for candidate in (part.strip() for part in selector_value.split("||") if part.strip()):
            locator = self.page.locator(candidate).first
            try:
                locator.wait_for(state="visible", timeout=timeout)
                return locator
            except PlaywrightTimeoutError as exc:
                if is_browser_crash(exc):
                    raise BrowserCrashError(str(exc)) from exc
                last_error = exc
        raise WosExportError(
            f"未找到“{name}”控件。WOS 页面可能已变更；请用 --selectors 提供更新后的定位器。"
        ) from last_error

    def _click(self, name: str, optional: bool = False) -> None:
        try:
            self._click_locator(self._visible_locator(name))
        except BrowserCrashError:
            raise
        except WosExportError:
            if not optional:
                raise

    def _click_locator(self, locator: Locator, *, no_wait_after: bool = False) -> None:
        try:
            locator.click(timeout=8_000, no_wait_after=no_wait_after)
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            if not self._cookie_overlay_visible():
                raise
            self.dismiss_cookie_banner()
            locator.click(timeout=8_000, no_wait_after=no_wait_after)

    def _fill(self, name: str, value: str) -> None:
        locator = self._visible_locator(name)
        try:
            locator.fill(value, timeout=8_000)
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            if not self._cookie_overlay_visible():
                raise
            self.dismiss_cookie_banner()
            locator.fill(value, timeout=8_000)

    def dismiss_export_overlay(self) -> None:
        """Close the WOS export form left open after an unsuccessful submission."""
        try:
            close_button = self.page.locator(".export-overlay button[aria-label='Close']").first
            if close_button.is_visible():
                close_button.click(timeout=2_000, force=True)
                self.page.wait_for_timeout(500)
        except PlaywrightError as exc:
            if is_browser_crash(exc):
                raise BrowserCrashError(str(exc)) from exc
            # Cleanup must not replace the original export failure.
            return
