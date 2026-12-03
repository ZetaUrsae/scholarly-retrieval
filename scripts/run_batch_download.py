from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wosapi.downloader import WoSBatchDownloader

if __name__ == "__main__":
    downloader = WoSBatchDownloader(str(ROOT / "configs" / "wosapi.local.ini"))
    output_file = downloader.fetch_all_records()
    print(f"Saved records to: {output_file}")
