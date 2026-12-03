from wosapi.downloader import parse_record


def test_parse_record_basic_fields():
    hit = {
        "uid": "WOS:123",
        "title": "Example Title",
        "names": {"authors": [{"displayName": "Alice"}, {"displayName": "Bob"}]},
        "source": {"sourceTitle": "Journal A", "publishYear": 2026},
        "citations": [{"db": "WOS", "count": 7}],
        "types": ["Article"],
        "keywords": {"authorKeywords": ["remote sensing"]},
    }

    result = parse_record(hit)

    assert result["UID"] == "WOS:123"
    assert result["Journal"] == "Journal A"
    assert result["Citations"] == 7
    assert result["DocumentType"] == "Article"
