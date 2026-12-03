from pathlib import Path

import pandas as pd

from scholarly_data_observatory.vosviewer import csv_to_vosviewer_txt


def test_csv_to_tagged_text(tmp_path: Path) -> None:
    csv_path = tmp_path / "api.csv"
    pd.DataFrame(
        [
            {
                "UID": "WOS:1",
                "Title": "A study",
                "Authors": "Li, Ming; Wang, Lei",
                "Journal": "Journal X",
                "Year": "2025",
                "Citations": "10",
                "DocumentType": "Article",
                "AuthorKeywords": "remote sensing; cnn",
            },
            {
                "UID": "WOS:2",
                "Title": "No keywords",
                "Authors": "Zhang, San",
                "Journal": "Journal Y",
                "Year": "2024",
                "Citations": "0",
                "DocumentType": "Article",
                "AuthorKeywords": "",
            },
        ]
    ).to_csv(csv_path, index=False, encoding="utf-8-sig")

    out = tmp_path / "vosviewer.txt"
    summary = csv_to_vosviewer_txt(csv_path, out)

    text = out.read_text(encoding="utf-8")
    assert text.startswith("FN Clarivate Analytics Web of Science\nVR 1.0\n")
    assert "DE remote sensing; cnn\n" in text
    assert text.count("\nER\n") == 2
    assert summary["records_total"] == 2
    assert summary["records_with_keywords"] == 1
    assert summary["keyword_coverage"] == 50.0
    assert summary["unique_keywords"] == 2
