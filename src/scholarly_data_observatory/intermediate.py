"""Write canonical records to the unified intermediate table.

The intermediate CSV uses the same column aliases as the analysis chain, plus
provenance columns, so it can be consumed both by people and by pandas code
without a second mapping layer.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from .schema import CanonicalRecord

PROVENANCE_FIELDS = ("Source Database", "Source File")


def records_to_frame(records: Iterable[CanonicalRecord]) -> pd.DataFrame:
    rows = []
    for record in records:
        row = record.as_analysis_row()
        row["Source Database"] = record.source_database
        row["Source File"] = record.source_file
        rows.append(row)
    columns = list(rows[0].keys()) if rows else []
    return pd.DataFrame(rows, columns=columns)


def write_intermediate(records: Iterable[CanonicalRecord], output: Path) -> Path:
    frame = records_to_frame(records)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False, encoding="utf-8-sig")
    return output
