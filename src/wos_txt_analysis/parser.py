from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd


def _append_field(record: dict[str, list[str]], tag: str, value: str) -> None:
    if value:
        record[tag].append(value)


def parse_wos_txt(file_path: Path) -> list[dict[str, str]]:
    """Parse a WoS tagged plain text file into record dictionaries."""
    if not file_path.exists():
        raise FileNotFoundError(f"WoS txt file not found: {file_path}")

    records: list[dict[str, str]] = []
    current: dict[str, list[str]] = defaultdict(list)
    current_tag: str | None = None

    for raw_line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        # WoS record boundary may appear as plain "ER" line.
        if stripped == "ER":
            normalized = {k: "; ".join(v) for k, v in current.items()}
            if normalized:
                records.append(normalized)
            current = defaultdict(list)
            current_tag = None
            continue

        tag = raw_line[:2]

        # Standard WoS tagged line: two-letter tag + space + value.
        if len(raw_line) >= 3 and tag.isalpha() and raw_line[2] == " ":
            value = raw_line[3:].strip()
            current_tag = tag

            _append_field(current, tag, value)
            continue

        # Continuation line for the previous tag.
        if current_tag is not None:
            _append_field(current, current_tag, raw_line.strip())

    # Defensive flush if file ends without ER.
    if current:
        records.append({k: "; ".join(v) for k, v in current.items()})

    return records


def records_to_dataframe(records: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(records)
