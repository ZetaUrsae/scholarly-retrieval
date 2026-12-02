from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .errors import WosExportError


@dataclass(frozen=True, slots=True)
class ExportChunk:
    """An inclusive slice of result records."""

    start: int
    end: int

    @property
    def count(self) -> int:
        return self.end - self.start + 1


@dataclass(frozen=True, slots=True)
class DownloadRecord:
    start: int
    end: int
    filename: str
    downloaded_at: str
    record_count: int | None = None
    query_fingerprint: str = ""
    record_content: str = ""
    file_format: str = "plain-text"


class Manifest:
    """Append-only JSON manifest for successfully downloaded chunks."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.records = self._load()

    def _load(self) -> list[DownloadRecord]:
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return [DownloadRecord(**entry) for entry in data]

    def contains(self, chunk: ExportChunk) -> bool:
        return self.get(chunk) is not None

    def get(self, chunk: ExportChunk) -> DownloadRecord | None:
        return next(
            (
                record
                for record in self.records
                if record.start == chunk.start and record.end == chunk.end
            ),
            None,
        )

    def covered_records(self, chunk: ExportChunk) -> list[DownloadRecord]:
        """Return completed records that overlap the requested inclusive range."""
        return sorted(
            (
                record
                for record in self.records
                if record.end >= chunk.start and record.start <= chunk.end
            ),
            key=lambda record: (record.start, record.end),
        )

    def uncovered_chunks(self, chunk: ExportChunk) -> list[ExportChunk]:
        """Subtract completed manifest ranges from a requested export range."""
        cursor = chunk.start
        gaps: list[ExportChunk] = []
        for record in self.covered_records(chunk):
            if record.start > cursor:
                gaps.append(ExportChunk(start=cursor, end=min(record.start - 1, chunk.end)))
            cursor = max(cursor, record.end + 1)
            if cursor > chunk.end:
                break
        if cursor <= chunk.end:
            gaps.append(ExportChunk(start=cursor, end=chunk.end))
        return gaps

    def check_identity(
        self, fingerprint: str, record_content: str, file_format: str = "plain-text"
    ) -> None:
        """Reject a manifest produced by a different query or export format."""
        for record in self.records:
            if not record.query_fingerprint:
                continue
            if (
                record.query_fingerprint != fingerprint
                or record.record_content != record_content
                or record.file_format != file_format
            ):
                raise WosExportError(
                    "输出目录的 manifest.json 属于另一组查询或导出内容；"
                    "请更换 output_dir，或在确认后移走该清单。"
                )

    def remove(self, record: DownloadRecord) -> None:
        """Drop a completed record so its range can be exported again."""
        self.records = [item for item in self.records if item != record]
        self._write()

    def add(
        self,
        chunk: ExportChunk,
        filename: str,
        record_count: int | None = None,
        *,
        fingerprint: str = "",
        record_content: str = "",
        file_format: str = "plain-text",
    ) -> None:
        self.records.append(
            DownloadRecord(
                start=chunk.start,
                end=chunk.end,
                filename=filename,
                downloaded_at=datetime.now(timezone.utc).isoformat(),
                record_count=record_count,
                query_fingerprint=fingerprint,
                record_content=record_content,
                file_format=file_format,
            )
        )
        self._write()

    def _write(self) -> None:
        """Write the manifest atomically so an interrupted run cannot corrupt it."""
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(
            json.dumps([asdict(record) for record in self.records], ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)
