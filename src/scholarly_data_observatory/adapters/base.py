"""Adapter contract for plugging in new bibliographic data sources.

To add a new database (e.g. Scopus, OpenAlex, CNKI):

1. Subclass BaseAdapter and implement ``load`` to return canonical records.
2. Register the class with ``register_adapter``.
3. Add a test that checks the mapping of one real sample record.

No changes to the analysis pipeline are needed, because canonical records are
converted to the pipeline's existing column aliases via ``as_analysis_row``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterable

from ..schema import CanonicalRecord


class BaseAdapter(ABC):
    """Convert one source format into canonical records."""

    name: str = "base"

    @abstractmethod
    def load(self, paths: Iterable[Path]) -> list[CanonicalRecord]:
        """Read source files and return canonical records.

        Implementations must set ``source_database`` and ``source_file`` on
        every record so provenance is preserved end to end.
        """

    @staticmethod
    def _as_paths(paths: Iterable[Path | str]) -> list[Path]:
        result: list[Path] = []
        for item in paths:
            path = Path(item).expanduser()
            if path.is_dir():
                result.extend(sorted(path.rglob("*")))
            elif path.exists():
                result.append(path)
        return [p for p in result if p.is_file()]


_ADAPTERS: dict[str, type[BaseAdapter]] = {}


def register_adapter(adapter_cls: type[BaseAdapter]) -> None:
    """Register an adapter class under its ``name``."""
    _ADAPTERS[adapter_cls.name] = adapter_cls


def get_adapter(name: str) -> BaseAdapter:
    """Return an adapter instance by registered name."""
    try:
        return _ADAPTERS[name]()
    except KeyError as exc:
        raise ValueError(
            f"Unknown source adapter: {name}. Available: {', '.join(sorted(_ADAPTERS))}"
        ) from exc


def list_adapters() -> list[str]:
    """Names of all registered adapters."""
    return sorted(_ADAPTERS)
