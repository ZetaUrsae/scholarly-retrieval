"""Helpers for binding exported files to the query that produced them."""

from __future__ import annotations

import hashlib


def compute_query_fingerprint(
    url: str, record_content: str, file_format: str = "plain-text"
) -> str:
    """Return a short stable fingerprint for a query and export format."""
    payload = f"{file_format}|{record_content}|{url}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]
