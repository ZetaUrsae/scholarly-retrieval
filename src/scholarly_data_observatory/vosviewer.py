"""Export a WoS Starter API CSV into VOSviewer-readable WoS tagged text.

VOSviewer's "Web of Science" reader accepts tagged plain-text records
(FN/VR header, PT/AU/TI/DE/... fields, ER terminator). The Starter API CSV
has different column names, so this module builds minimal but valid tagged
records. Author keywords are written to DE, the field VOSviewer uses for
"Author keywords" co-occurrence analysis.

Only fields available in the CSV are emitted. Missing values are skipped
rather than filled with placeholders, so no fabricated data enters the map.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd

COLUMN_TAGS = [
    ("UID", "UT"),
    ("Title", "TI"),
    ("Authors", "AU"),
    ("Journal", "SO"),
    ("Year", "PY"),
    ("Citations", "TC"),
    ("DocumentType", "DT"),
    ("AuthorKeywords", "DE"),
    ("KeywordsPlus", "ID"),
    ("WoSCategory", "WC"),
]


def _value(row: pd.Series, column: str) -> str:
    if column not in row.index:
        return ""
    value = row[column]
    if pd.isna(value):
        return ""
    return str(value).strip()


def _split_keywords(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def csv_to_vosviewer_txt(
    input_csv: Path | str,
    output_txt: Path | str,
    keyword_column: str = "AuthorKeywords",
) -> dict[str, object]:
    """Convert an API CSV to tagged text and return a quality summary.

    The summary lets the caller verify how many records actually carry the
    keyword field before opening the file in VOSviewer.
    """
    input_csv = Path(input_csv)
    output_txt = Path(output_txt)
    frame = pd.read_csv(input_csv, dtype=str, encoding="utf-8-sig")

    if keyword_column not in frame.columns:
        raise ValueError(
            f"CSV has no '{keyword_column}' column. Found: {', '.join(frame.columns)}"
        )

    output_txt.parent.mkdir(parents=True, exist_ok=True)
    stats: Counter[str] = Counter()
    keyword_counts: Counter[str] = Counter()

    with output_txt.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("FN Clarivate Analytics Web of Science\n")
        handle.write("VR 1.0\n")

        for _, row in frame.iterrows():
            has_keyword = False
            handle.write("PT J\n")

            for column, tag in COLUMN_TAGS:
                value = _value(row, column)
                if not value:
                    continue
                if tag == "AU":
                    authors = _split_keywords(value)
                    if not authors:
                        continue
                    handle.write(f"AU {authors[0]}\n")
                    for author in authors[1:]:
                        handle.write(f"   {author}\n")
                    stats["records_with_authors"] += 1
                    continue
                if tag == "DE":
                    keywords = _split_keywords(value)
                    if not keywords:
                        continue
                    # VOSviewer splits DE values on semicolons.
                    handle.write(f"DE {'; '.join(keywords)}\n")
                    keyword_counts.update(keywords)
                    stats["records_with_keywords"] += 1
                    has_keyword = True
                    continue
                handle.write(f"{tag} {value}\n")

            handle.write("ER\n")
            handle.write("\n")
            stats["records_total"] += 1
            if has_keyword:
                stats["records_with_keyword_field"] += 1

    return {
        "output": str(output_txt),
        "records_total": stats["records_total"],
        "records_with_keywords": stats["records_with_keywords"],
        "keyword_coverage": (
            round(stats["records_with_keywords"] / stats["records_total"] * 100, 1)
            if stats["records_total"]
            else 0.0
        ),
        "unique_keywords": len(keyword_counts),
    }
