"""Adapter for Web of Science tagged plain-text exports (FN/VR/PT/.../ER)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from wos_txt_analysis.parser import parse_wos_txt

from ..schema import CanonicalRecord
from .base import BaseAdapter, register_adapter


def _split(*values: str) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        for item in value.split(";"):
            item = item.strip()
            if item and item not in result:
                result.append(item)
    return tuple(result)


def _first(record: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = record.get(key, "").strip()
        if value:
            return value
    return ""


class WosTxtAdapter(BaseAdapter):
    name = "wos_txt"

    def load(self, paths: Iterable[Path | str]) -> list[CanonicalRecord]:
        records: list[CanonicalRecord] = []
        for path in self._as_paths(paths):
            if path.suffix.lower() != ".txt":
                continue
            for raw in parse_wos_txt(path):
                records.append(
                    CanonicalRecord(
                        record_id=_first(raw, "UT", "DI", "WOS:UT"),
                        title=_first(raw, "TI", "Title"),
                        authors=_split(_first(raw, "AU")),
                        author_full=_split(_first(raw, "AF")),
                        organizations=_split(_first(raw, "C1")),
                        reprint_addresses=_split(_first(raw, "RP")),
                        year=_first(raw, "PY", "Publication Year"),
                        journal=_first(raw, "SO", "Source title"),
                        keywords=_split(raw.get("DE", ""), raw.get("ID", "")),
                        citations=_first(raw, "TC", "Times Cited"),
                        document_type=_first(raw, "DT", "Document Type"),
                        source_database="wos",
                        source_file=str(path),
                    )
                )
        return records


register_adapter(WosTxtAdapter)
