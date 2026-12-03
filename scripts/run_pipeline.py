"""Script entry point for the unified pipeline (F5 / direct invocation)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from scholarly_data_observatory.pipeline import run_main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run_main())
