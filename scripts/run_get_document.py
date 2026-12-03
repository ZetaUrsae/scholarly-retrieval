from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wosapi.client import WoSClient

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--uid", required=True)
    args = parser.parse_args()

    client = WoSClient.from_config(str(ROOT / "configs" / "wosapi.local.ini"))
    data = client.get_document(args.uid)
    print(json.dumps(data, indent=2, ensure_ascii=False))
