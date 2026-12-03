from __future__ import annotations

from dataclasses import dataclass

import requests

from .config import load_config


@dataclass
class WoSClient:
    api_key: str
    base_url: str
    timeout: int = 30

    @classmethod
    def from_config(cls, config_path: str | None = None) -> "WoSClient":
        config = load_config(config_path)
        return cls(
            api_key=config.get("wos_api", "key"),
            base_url=config.get("wos_api", "url"),
            timeout=config.getint("settings", "timeout", fallback=30),
        )

    def _headers(self) -> dict[str, str]:
        return {"X-ApiKey": self.api_key}

    def search_documents(
        self, query: str, database: str = "WOS", limit: int = 10, page: int = 1
    ) -> dict:
        response = requests.get(
            f"{self.base_url}/documents",
            headers=self._headers(),
            params={"q": query, "db": database, "limit": limit, "page": page},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def get_document(self, uid: str, detail: str = "full") -> dict:
        response = requests.get(
            f"{self.base_url}/documents/{uid}",
            headers=self._headers(),
            params={"detail": detail},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()
