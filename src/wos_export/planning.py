from __future__ import annotations

from collections.abc import Iterator

from .models import ExportChunk

ALLOWED_CHUNK_SIZES = (100, 500, 1000)
DEFAULT_CHUNK_SIZES = {
    "full-record-and-cited-references": 500,
}


def default_chunk_size(record_content: str) -> int:
    """Return the WOS maximum used by default for the chosen record content."""
    return DEFAULT_CHUNK_SIZES.get(record_content, 1000)


def plan_chunks(start: int, end: int, chunk_size: int) -> Iterator[ExportChunk]:
    """Yield inclusive export ranges without exceeding the requested size."""
    if start < 1:
        raise ValueError("起始记录必须大于或等于 1。")
    if end < start:
        raise ValueError("结束记录不能小于起始记录。")
    if chunk_size not in ALLOWED_CHUNK_SIZES:
        raise ValueError("每批数量只能是 100、500 或 1000。")

    current = start
    while current <= end:
        chunk_end = min(current + chunk_size - 1, end)
        yield ExportChunk(start=current, end=chunk_end)
        current = chunk_end + 1


def split_chunk(chunk: ExportChunk, minimum_size: int) -> tuple[ExportChunk, ExportChunk]:
    """Split a failed range in two while respecting the configured retry floor."""
    if minimum_size < 1:
        raise ValueError("备用分块的最小数量必须大于或等于 1。")
    if chunk.count <= minimum_size:
        raise ValueError("当前分块已达到备用分块的最小数量，不能继续拆分。")

    left_count = min(max(minimum_size, chunk.count // 2), chunk.count - 1)
    left = ExportChunk(start=chunk.start, end=chunk.start + left_count - 1)
    return left, ExportChunk(start=left.end + 1, end=chunk.end)
