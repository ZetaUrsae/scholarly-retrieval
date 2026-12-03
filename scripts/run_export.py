"""F5 entry point for the WOS exporter.

Edit config/export.json before running this file in VS Code.
"""

from __future__ import annotations

import json
from pathlib import Path

from wos_export.errors import WosExportError
from wos_export.logging_setup import configure_logging
from wos_export.orchestration import run_export
from wos_export.page import RECORD_CONTENT_OPTIONS, load_selectors
from wos_export.planning import ALLOWED_CHUNK_SIZES, default_chunk_size

PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_PATH = PROJECT_ROOT / "configs" / "export.example.json"
LOCAL_CONFIG_PATH = PROJECT_ROOT / "configs" / "export.local.json"


def _read_config_file(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise WosExportError(f"无法读取配置文件：{path}") from exc
    except json.JSONDecodeError as exc:
        raise WosExportError(f"配置文件 JSON 格式错误：{path}") from exc
    if not isinstance(data, dict):
        raise WosExportError(f"配置文件顶层必须是 JSON 对象：{path}")
    return data


def project_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_config() -> dict[str, object]:
    config = _read_config_file(CONFIG_PATH)
    if LOCAL_CONFIG_PATH.exists():
        config.update(_read_config_file(LOCAL_CONFIG_PATH))
    return config


def main() -> None:
    config = load_config()
    required = {"url", "file_format", "record_content"}
    missing = required - set(config)
    if missing:
        raise WosExportError(f"配置文件缺少字段：{', '.join(sorted(missing))}")

    if config["file_format"] != "plain-text":
        raise WosExportError("当前 F5 入口仅支持 file_format: plain-text。")
    if config["record_content"] not in RECORD_CONTENT_OPTIONS:
        raise WosExportError("record_content 不是支持的 WOS Record Content 选项。")

    chunk_size = int(config.get("chunk_size", default_chunk_size(str(config["record_content"]))))
    if chunk_size not in ALLOWED_CHUNK_SIZES:
        raise WosExportError("chunk_size 只能是 100、500 或 1000。")

    delay_seconds = float(config.get("delay_seconds", 5))
    if delay_seconds < 0:
        raise WosExportError("delay_seconds 不能为负数。")
    fallback_min_chunk_size = int(config.get("fallback_min_chunk_size", 1))
    if fallback_min_chunk_size < 1:
        raise WosExportError("fallback_min_chunk_size 必须大于或等于 1。")
    download_timeout_seconds = float(config.get("download_timeout_seconds", 60))
    if download_timeout_seconds <= 0:
        raise WosExportError("download_timeout_seconds 必须大于 0。")
    fail_on_unresolved = bool(config.get("fail_on_unresolved", True))
    max_consecutive_failures = int(config.get("max_consecutive_failures", 3))
    if max_consecutive_failures < 1:
        raise WosExportError("max_consecutive_failures 必须大于或等于 1。")
    log_file_value = config.get("log_file")

    selector_path = config.get("selectors")
    configure_logging(log_file=project_path(str(log_file_value)) if log_file_value else None)
    print(f"读取配置：{CONFIG_PATH}")
    if LOCAL_CONFIG_PATH.exists():
        print(f"已合并本地覆盖配置：{LOCAL_CONFIG_PATH}")

    run_export(
        url=str(config["url"]),
        start=int(config.get("start", 1)),
        chunk_size=chunk_size,
        output_dir=project_path(str(config.get("output_dir", "downloads"))),
        profile_dir=project_path(str(config["profile_dir"])) if config.get("profile_dir") else None,
        selectors=load_selectors(project_path(str(selector_path)))
        if selector_path
        else load_selectors(None),
        headless=bool(config.get("headless", False)),
        delay_seconds=delay_seconds,
        record_content=str(config["record_content"]),
        fallback_min_chunk_size=fallback_min_chunk_size,
        download_timeout_seconds=download_timeout_seconds,
        fail_on_unresolved=fail_on_unresolved,
        max_consecutive_failures=max_consecutive_failures,
    )


if __name__ == "__main__":
    main()
