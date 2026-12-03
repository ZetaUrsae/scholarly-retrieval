"""Source adapters. Import this module to populate the adapter registry."""

from .base import BaseAdapter, get_adapter, list_adapters, register_adapter
from .wos_api import WosApiAdapter
from .wos_txt import WosTxtAdapter

__all__ = [
    "BaseAdapter",
    "WosApiAdapter",
    "WosTxtAdapter",
    "get_adapter",
    "list_adapters",
    "register_adapter",
]
