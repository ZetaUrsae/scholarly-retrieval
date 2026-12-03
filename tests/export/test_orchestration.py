from pathlib import Path

import pytest

from wos_export import orchestration
from wos_export.errors import (
    BrowserCrashError,
    ChunkExportError,
    DownloadTimeoutError,
    WosExportError,
)
from wos_export.identity import compute_query_fingerprint
from wos_export.models import ExportChunk, Manifest


class FakeResults:
    default_total = 1000
    default_behavior = None

    def __init__(self, page, selectors, *, allow_manual_cookie_action=False):
        self.total = type(self).default_total
        self.behavior = type(self).default_behavior
        self.calls: list[tuple[int, int]] = []

    def open(self, url: str) -> None:
        return None

    def total_record_count(self) -> int:
        return self.total

    def dismiss_export_overlay(self) -> None:
        return None

    def export_chunk(self, chunk, target, record_content, timeout):
        self.calls.append((chunk.start, chunk.end))
        if self.behavior is not None:
            injected = self.behavior(chunk, target, len(self.calls))
            if injected is not None:
                return injected
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("PT J\nER\n" * chunk.count, encoding="utf-8")
        return chunk.count


class FakeContext:
    def __init__(self) -> None:
        self.closed = False

    def new_page(self):
        return object()

    def close(self) -> None:
        self.closed = True


class FakeBrowser:
    def __init__(self, context: FakeContext) -> None:
        self.context = context

    def new_context(self, **kwargs):
        return self.context


class FakeChromium:
    def __init__(self, context: FakeContext) -> None:
        self.context = context

    def launch(self, **kwargs):
        return FakeBrowser(self.context)

    def launch_persistent_context(self, **kwargs):
        return self.context


class FakePlaywright:
    def __init__(self, context: FakeContext) -> None:
        self.chromium = FakeChromium(context)


class FakeSyncPlaywright:
    def __init__(self, playwright: FakePlaywright) -> None:
        self.playwright = playwright

    def __enter__(self):
        return self.playwright

    def __exit__(self, *args):
        return False


@pytest.fixture(autouse=True)
def fake_browser(monkeypatch):
    FakeResults.default_total = 1000
    FakeResults.default_behavior = None
    context = FakeContext()
    playwright = FakePlaywright(context)
    monkeypatch.setattr(orchestration, "sync_playwright", lambda: FakeSyncPlaywright(playwright))
    monkeypatch.setattr(
        orchestration,
        "WosResultsPage",
        lambda page, selectors, *, allow_manual_cookie_action=False: FakeResults(
            page, selectors, allow_manual_cookie_action=allow_manual_cookie_action
        ),
    )
    return context


def run_fake_export(tmp_path: Path, **overrides):
    options = {
        "url": "https://example.org/wos/results",
        "start": 1,
        "chunk_size": 1000,
        "output_dir": tmp_path / "out",
        "profile_dir": None,
        "selectors": {},
        "headless": True,
        "delay_seconds": 0,
        "record_content": "full-record",
        "fallback_min_chunk_size": 1,
        "download_timeout_seconds": 1,
        "max_consecutive_failures": 3,
    }
    options.update(overrides)
    orchestration.run_export(**options)


def test_circuit_breaker_stops_after_consecutive_failures(tmp_path: Path) -> None:
    FakeResults.default_total = 3000
    FakeResults.default_behavior = lambda chunk, target, call: (_ for _ in ()).throw(
        ChunkExportError("记录数不符")
    )

    with pytest.raises(WosExportError, match="连续"):
        run_fake_export(tmp_path, max_consecutive_failures=2)


def test_browser_crash_is_fatal_without_split(tmp_path: Path) -> None:
    FakeResults.default_behavior = lambda chunk, target, call: (_ for _ in ()).throw(
        BrowserCrashError("Target crashed")
    )

    with pytest.raises(WosExportError, match="崩溃"):
        run_fake_export(tmp_path)


def test_download_timeout_retries_same_range_once(tmp_path: Path) -> None:
    def behavior(chunk, target, call):
        if call == 1:
            raise DownloadTimeoutError("等待下载超时")
        return None

    FakeResults.default_total = 10
    FakeResults.default_behavior = behavior

    run_fake_export(tmp_path, chunk_size=100)

    exported = tmp_path / "out" / "wos_000001-000010.txt"
    assert exported.exists()
    assert len(Manifest(tmp_path / "out" / "manifest.json").records) == 1


def test_manifest_identity_mismatch_is_rejected(tmp_path: Path) -> None:
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    manifest = Manifest(output_dir / "manifest.json")
    manifest.add(
        ExportChunk(1, 2),
        "wos_000001-000002.txt",
        2,
        fingerprint="old-fingerprint",
        record_content="full-record",
    )

    with pytest.raises(WosExportError, match="另一组查询"):
        run_fake_export(
            tmp_path,
            start=1,
            chunk_size=100,
            query_fingerprint="new-fingerprint",
        )


def test_invalid_manifest_record_is_reexported(tmp_path: Path) -> None:
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    fingerprint = compute_query_fingerprint("https://example.org/wos/results", "full-record")
    manifest = Manifest(output_dir / "manifest.json")
    manifest.add(
        ExportChunk(1, 2),
        "wos_000001-000002.txt",
        2,
        fingerprint=fingerprint,
        record_content="full-record",
    )
    broken = output_dir / "wos_000001-000002.txt"
    broken.write_text("PT J\nER\n", encoding="utf-8")

    FakeResults.default_total = 2
    run_fake_export(tmp_path, chunk_size=100, query_fingerprint=fingerprint)

    assert broken.read_text(encoding="utf-8").count("PT ") == 2
    reloaded = Manifest(output_dir / "manifest.json")
    assert len(reloaded.records) == 1
    assert reloaded.records[0].query_fingerprint == fingerprint


def test_manifest_write_is_atomic_on_failure(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "manifest.json"
    manifest = Manifest(path)
    manifest.add(ExportChunk(1, 2), "first.txt", 2)
    original = path.read_text(encoding="utf-8")

    def fail_write(self, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail_write)
    with pytest.raises(OSError):
        manifest.add(ExportChunk(3, 4), "second.txt", 2)

    assert path.read_text(encoding="utf-8") == original
