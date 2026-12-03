"""Scholarly Data Observatory.

A source-agnostic layer for collecting, normalizing, and analyzing scholarly
metadata. Built-in sources: WoS tagged text export and WoS Starter API.
New databases can be added by implementing an adapter (see adapters/base.py).
"""

from .schema import RECORD_FIELDS, CanonicalRecord

__all__ = ["CanonicalRecord", "RECORD_FIELDS"]
