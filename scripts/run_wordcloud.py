from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wosapi.wordclouding import generate_wordcloud

if __name__ == "__main__":
    outputs = generate_wordcloud(str(ROOT / "configs" / "wosapi.local.ini"))
    print(f"Generated {len(outputs)} files")
