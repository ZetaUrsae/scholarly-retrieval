"""Canonical record schema shared by all source adapters.

The canonical model is intentionally small: it keeps the fields the analysis
pipeline actually consumes, plus provenance fields for traceability. Adapters
map source-specific records to this model; downstream code only sees this model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

RECORD_FIELDS = (
    "record_id",
    "title",
    "authors",
    "author_full",
    "organizations",
    "reprint_addresses",
    "year",
    "journal",
    "keywords",
    "citations",
    "document_type",
    "source_database",
    "source_file",
)


@dataclass(frozen=True)
class CanonicalRecord:
    """One bibliographic record in source-agnostic form.

    List fields are kept as tuples of normalized strings. Empty values are
    represented by empty strings / tuples rather than None, so that the
    dataframe conversion is deterministic.
    """

    record_id: str = ""
    title: str = ""
    authors: tuple[str, ...] = field(default_factory=tuple)
    author_full: tuple[str, ...] = field(default_factory=tuple)
    organizations: tuple[str, ...] = field(default_factory=tuple)
    reprint_addresses: tuple[str, ...] = field(default_factory=tuple)
    year: str = ""
    journal: str = ""
    keywords: tuple[str, ...] = field(default_factory=tuple)
    citations: str = ""
    document_type: str = ""
    source_database: str = ""
    source_file: str = ""

    def as_analysis_row(self) -> dict[str, str]:
        """Map to the column aliases already recognized by the analysis chain.

        The scholar pipeline supports several candidate column names per field
        (e.g. AF / Author Full Names / Authors / AU). Using those aliases lets
        canonical records feed the same pipeline without changing its logic.
        """
        return {
            "UT": self.record_id,
            "TI": self.title,
            "AU": "; ".join(self.authors),
            "AF": "; ".join(self.author_full or self.authors),
            "C1": "; ".join(self.organizations),
            "RP": "; ".join(self.reprint_addresses),
            "PY": self.year,
            "SO": self.journal,
            "DE": "; ".join(self.keywords),
            "TC": self.citations,
            "DT": self.document_type,
        }
