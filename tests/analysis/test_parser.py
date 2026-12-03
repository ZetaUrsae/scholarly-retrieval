from pathlib import Path

from wos_txt_analysis.parser import parse_wos_txt


def test_parse_wos_txt_basic(tmp_path: Path) -> None:
    sample = """FN Clarivate Analytics Web of Science
VR 1.0
PT J
TI First Title
DE remote sensing; machine learning
PY 2025
ER
PT J
TI Second Title
ID geospatial ai; earth observation
PY 2026
ER
EF
"""

    txt_file = tmp_path / "savedrecs.txt"
    txt_file.write_text(sample, encoding="utf-8")

    records = parse_wos_txt(txt_file)

    assert len(records) == 2
    assert records[0]["TI"] == "First Title"
    assert records[0]["PY"] == "2025"
    assert "remote sensing" in records[0]["DE"]
    assert records[1]["TI"] == "Second Title"
    assert records[1]["PY"] == "2026"
