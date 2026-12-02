"""Exception types shared by the WOS exporter package."""

from __future__ import annotations


class WosExportError(RuntimeError):
    """Raised when the current WOS page or configuration cannot be used safely."""


class ChunkExportError(WosExportError):
    """Raised when a selected record range fails to download or validate."""


class DownloadTimeoutError(ChunkExportError):
    """Raised when WOS does not produce a download within the configured time."""


class BrowserCrashError(WosExportError):
    """Raised when the Chromium process or its context is no longer alive."""
