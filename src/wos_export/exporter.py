"""Backward-compatible facade for the WOS exporter package.

New code should import from the focused modules: ``errors``, ``page``,
``orchestration``, ``models``, and ``planning``.
"""

from __future__ import annotations

from .errors import BrowserCrashError, ChunkExportError, DownloadTimeoutError, WosExportError
from .orchestration import run_export
from .page import (
    RECORD_CONTENT_OPTIONS,
    WosResultsPage,
    count_plain_text_records,
    load_selectors,
    parse_total_record_count,
    write_fallback_log,
    write_unresolved_log,
)
from .planning import default_chunk_size

__all__ = [
    "BrowserCrashError",
    "ChunkExportError",
    "DownloadTimeoutError",
    "RECORD_CONTENT_OPTIONS",
    "WosExportError",
    "WosResultsPage",
    "count_plain_text_records",
    "default_chunk_size",
    "load_selectors",
    "parse_total_record_count",
    "run_export",
    "write_fallback_log",
    "write_unresolved_log",
]
