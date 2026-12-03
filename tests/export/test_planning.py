from pathlib import Path

import pytest

from wos_export.models import Manifest
from wos_export.page import count_plain_text_records, parse_total_record_count
from wos_export.planning import default_chunk_size, plan_chunks, split_chunk


def test_plan_chunks_splits_and_keeps_final_remainder() -> None:
    chunks = list(plan_chunks(1, 1201, 500))

    assert [(chunk.start, chunk.end, chunk.count) for chunk in chunks] == [
        (1, 500, 500),
        (501, 1000, 500),
        (1001, 1201, 201),
    ]


@pytest.mark.parametrize("args", [(0, 100, 500), (10, 9, 500), (1, 10, 200)])
def test_plan_chunks_rejects_invalid_ranges(args: tuple[int, int, int]) -> None:
    with pytest.raises(ValueError):
        list(plan_chunks(*args))


def test_manifest_persists_and_detects_completed_chunk(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    manifest = Manifest(path)
    chunk = next(plan_chunks(1, 500, 500))

    manifest.add(chunk, "wos_000001-000500.txt")

    reloaded = Manifest(path)
    assert reloaded.contains(chunk)
    assert reloaded.records[0].filename == "wos_000001-000500.txt"


def test_manifest_returns_only_uncovered_ranges(tmp_path: Path) -> None:
    manifest = Manifest(tmp_path / "manifest.json")
    manifest.add(next(plan_chunks(1, 250, 500)), "first.txt")
    manifest.add(next(plan_chunks(251, 500, 500)), "second.txt")

    assert manifest.uncovered_chunks(next(plan_chunks(1, 500, 500))) == []
    assert [
        (chunk.start, chunk.end)
        for chunk in manifest.uncovered_chunks(next(plan_chunks(1, 750, 1000)))
    ] == [(501, 750)]


def test_count_plain_text_records_counts_pt_tags(tmp_path: Path) -> None:
    export_file = tmp_path / "records.txt"
    export_file.write_text(
        "FN Clarivate\nPT J\nTI First\nER\nPT B\nTI Second\nER\n", encoding="utf-8"
    )

    assert count_plain_text_records(export_file) == 2


def test_split_chunk_halves_failed_range() -> None:
    chunk = next(plan_chunks(1, 1000, 1000))

    first, second = split_chunk(chunk, minimum_size=1)

    assert (first.start, first.end, first.count) == (1, 500, 500)
    assert (second.start, second.end, second.count) == (501, 1000, 500)


def test_default_chunk_size_depends_on_record_content() -> None:
    assert default_chunk_size("full-record-and-cited-references") == 500
    assert default_chunk_size("full-record") == 1000


def test_parse_total_record_count() -> None:
    assert parse_total_record_count("0/14,927") == 14927
    assert parse_total_record_count("not a result total") is None
