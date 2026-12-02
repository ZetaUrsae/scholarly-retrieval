from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .errors import WosExportError
from .logging_setup import configure_logging
from .orchestration import run_export
from .page import RECORD_CONTENT_OPTIONS, load_selectors
from .planning import ALLOWED_CHUNK_SIZES, default_chunk_size


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="在已授权的 Web of Science 会话中分批导出全记录文本文件。"
    )
    parser.add_argument("--url", required=True, help="WOS 检索结果页 URL")
    parser.add_argument("--start", type=int, default=1, help="起始记录（默认：1）")
    parser.add_argument(
        "--chunk-size",
        type=int,
        choices=ALLOWED_CHUNK_SIZES,
        help="每批记录数；未设置时按 Record Content 自动选择 WOS 上限",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("downloads"), help="下载目录")
    parser.add_argument(
        "--profile-dir", type=Path, default=Path(".wos-profile"), help="持久化浏览器登录状态目录"
    )
    parser.add_argument("--selectors", type=Path, help="自定义 Playwright 选择器 JSON 文件")
    parser.add_argument(
        "--file-format",
        choices=("plain-text",),
        default="plain-text",
        help="导出文件格式；当前支持 Plain Text File（默认：plain-text）",
    )
    parser.add_argument(
        "--record-content",
        choices=tuple(RECORD_CONTENT_OPTIONS),
        default="full-record",
        help="WOS Record Content 选项（默认：full-record）",
    )
    parser.add_argument("--headless", action="store_true", help="无界面模式（需已有登录状态）")
    parser.add_argument(
        "--delay-seconds",
        type=float,
        default=5.0,
        help="每个成功导出批次后的固定等待秒数（默认：5）",
    )
    parser.add_argument(
        "--fallback-min-chunk-size",
        type=int,
        default=1,
        help="导出失败时自动二分重试的最小记录数（默认：1）",
    )
    parser.add_argument(
        "--download-timeout-seconds",
        type=float,
        default=60,
        help="等待 WOS 下载生成的最长秒数（默认：60）",
    )
    parser.add_argument(
        "--allow-unresolved",
        action="store_true",
        help="存在无法导出的待重试范围时不以错误退出（仅输出警告）",
    )
    parser.add_argument(
        "--max-consecutive-failures",
        type=int,
        default=3,
        help="连续失败多少个分块后停止，避免无限二分（默认：3）",
    )
    parser.add_argument("--log-file", type=Path, help="可选日志文件路径")
    parser.add_argument(
        "--dry-run", action="store_true", help="打开结果页并读取当前总数，但不执行导出"
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    configure_logging(log_file=args.log_file)
    try:
        chunk_size = args.chunk_size or default_chunk_size(args.record_content)
        if args.delay_seconds < 0:
            raise ValueError("批次间等待时间不能为负数。")
        if args.fallback_min_chunk_size < 1:
            raise ValueError("备用分块的最小数量必须大于或等于 1。")
        if args.download_timeout_seconds <= 0:
            raise ValueError("下载等待时间必须大于 0。")
        if args.max_consecutive_failures < 1:
            raise ValueError("连续失败上限必须大于或等于 1。")
        run_export(
            url=args.url,
            start=args.start,
            chunk_size=chunk_size,
            output_dir=args.output_dir,
            profile_dir=args.profile_dir,
            selectors=load_selectors(args.selectors),
            headless=args.headless,
            delay_seconds=args.delay_seconds,
            record_content=args.record_content,
            fallback_min_chunk_size=args.fallback_min_chunk_size,
            download_timeout_seconds=args.download_timeout_seconds,
            dry_run=args.dry_run,
            fail_on_unresolved=not args.allow_unresolved,
            max_consecutive_failures=args.max_consecutive_failures,
        )
    except (ValueError, WosExportError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
