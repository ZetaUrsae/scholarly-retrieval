"""Adapter for Web of Science Starter API CSV exports."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from ..schema import CanonicalRecord
from .base import BaseAdapter, register_adapter


def _split(value: object) -> tuple[str, ...]:
    if value is None or not isinstance(value, str):
        return tuple()
    return tuple(x.strip() for x in value.split(";") if x.strip())


def _text(value: object) -> str:
    if value is None or not isinstance(value, str):
        return ""
    return value.strip()


class WosApiAdapter(BaseAdapter):
    name = "wos_api"

    def load(self, paths: Iterable[Path | str]) -> list[CanonicalRecord]:
        records: list[CanonicalRecord] = []
        for path in self._as_paths(paths):
            if path.suffix.lower() != ".csv":
                continue
            frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
            for _, row in frame.iterrows():
                records.append(
                    CanonicalRecord(
                        record_id=_text(row.get("UID")),
                        title=_text(row.get("Title")),
                        authors=_split(row.get("Authors")),
                        journal=_text(row.get("Journal")),
                        year=_text(row.get("Year")),
                        citations=_text(row.get("Citations")),
                        document_type=_text(row.get("DocumentType")),
                        keywords=_split(row.get("AuthorKeywords")),
                        source_database="wos-api",
                        source_file=str(path),
                    )
                )
        return records


register_adapter(WosApiAdapter)
