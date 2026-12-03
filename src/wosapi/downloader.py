from __future__ import annotations

import time
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from .client import WoSClient
from .config import load_config


def parse_record(hit: dict) -> dict:
    if isinstance(hit, dict) and "data" in hit:
        hit = hit["data"]
    elif isinstance(hit, list) and hit:
        hit = hit[0]

    uid = hit.get("uid")
    title = hit.get("title")

    authors = []
    if "names" in hit and "authors" in hit["names"]:
        authors = [a.get("displayName", "") for a in hit["names"]["authors"]]

    journal = ""
    year = None
    if "source" in hit and isinstance(hit.get("source"), dict):
        journal = hit["source"].get("sourceTitle", "")
        year = hit["source"].get("publishYear")

    citations = 0
    if "citations" in hit and isinstance(hit["citations"], list):
        for cit in hit["citations"]:
            if cit.get("db") == "WOS":
                citations = cit.get("count", 0)
                break

    doc_type = hit.get("types", [None])[0] if hit.get("types") else None

    record = {
        "UID": uid,
        "Title": title,
        "Authors": "; ".join(authors),
        "Journal": journal,
        "Year": year,
        "Citations": citations,
        "DocumentType": doc_type,
    }

    if "abstracts" in hit and isinstance(hit["abstracts"], list) and hit["abstracts"]:
        record["Abstract"] = hit["abstracts"][0].get("value", "")

    if "keywords" in hit and isinstance(hit["keywords"], dict):
        kw_list = hit["keywords"].get("authorKeywords")
        if isinstance(kw_list, list) and kw_list:
            record["AuthorKeywords"] = "; ".join(kw_list)

        kp_list = hit["keywords"].get("keywordsPlus")
        if isinstance(kp_list, list) and kp_list:
            record["KeywordsPlus"] = "; ".join(kp_list)

    if "categories" in hit and isinstance(hit["categories"], list):
        cats = [cat.get("value") for cat in hit["categories"] if "value" in cat]
        if cats:
            record["WoSCategory"] = "; ".join(cats)

    return record


class WoSBatchDownloader:
    def __init__(self, config_path: str | None = None):
        config = load_config(config_path)
        self.client = WoSClient.from_config(config_path)
        self.query = config.get("search_params", "query")
        self.output_file = config.get(
            "search_params", "output_file", fallback="data/processed/wos_results.csv"
        )

    def fetch_single_record(self, uid: str) -> dict | None:
        try:
            return self.client.get_document(uid)
        except Exception:
            return None

    def collect_uids(self, query: str, database: str = "WOS") -> list[str]:
        uids: list[str] = []
        page = 1
        while True:
            data = self.client.search_documents(
                query=query, database=database, limit=100, page=page
            )
            hits = data.get("hits", [])
            if not hits:
                break
            uids.extend([h.get("uid") for h in hits if h.get("uid")])
            if len(hits) < 100:
                break
            page += 1
            time.sleep(0.3)
        return uids

    def _save_rows(self, rows: Iterable[dict], output_file: str, append: bool) -> None:
        rows = list(rows)
        if not rows:
            return

        out_path = Path(output_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame(rows)
        desired_columns = [
            "UID",
            "Title",
            "Authors",
            "Journal",
            "Year",
            "Citations",
            "DocumentType",
            "Abstract",
            "AuthorKeywords",
            "KeywordsPlus",
            "WoSCategory",
        ]
        final_columns = [col for col in desired_columns if col in df.columns]
        df = df[final_columns]

        mode = "a" if append else "w"
        header = not append or not out_path.exists()
        df.to_csv(out_path, index=False, encoding="utf-8-sig", mode=mode, header=header)

    def fetch_all_records(self, query: str | None = None, database: str = "WOS") -> str:
        query = query or self.query
        output_file = self.output_file
        all_records: list[dict] = []
        page = 1
        limit = 50
        need_detailed_fetch = False
        batch_size = 1000

        while True:
            data = self.client.search_documents(
                query=query, database=database, limit=limit, page=page
            )
            hits = data.get("hits", [])
            if not hits:
                break

            if page == 1:
                first_hit = hits[0]
                has_keywords = "keywords" in first_hit
                has_abstracts = "abstracts" in first_hit
                if not has_keywords and not has_abstracts:
                    need_detailed_fetch = True
                    break

            for hit in hits:
                record = parse_record(hit)
                if record:
                    all_records.append(record)

            if len(all_records) >= batch_size:
                self._save_rows(all_records, output_file, append=True)
                all_records = []

            if len(hits) < limit:
                break
            page += 1
            time.sleep(0.2)

        if need_detailed_fetch:
            for uid in self.collect_uids(query, database):
                detailed_data = self.fetch_single_record(uid)
                if detailed_data:
                    record = parse_record(detailed_data)
                    if record:
                        all_records.append(record)

                if len(all_records) >= batch_size:
                    self._save_rows(all_records, output_file, append=True)
                    all_records = []
                time.sleep(0.2)

        if all_records:
            self._save_rows(all_records, output_file, append=True)

        return output_file
