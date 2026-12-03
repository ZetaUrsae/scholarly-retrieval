"""Installed console entry point."""

from __future__ import annotations

from .pipeline import run_main


def main() -> None:
    raise SystemExit(run_main())
