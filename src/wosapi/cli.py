from __future__ import annotations

import argparse
import json

from .client import WoSClient
from .downloader import WoSBatchDownloader
from .wordclouding import generate_wordcloud


def main() -> None:
    parser = argparse.ArgumentParser(description="WoS API tools")
    parser.add_argument("--config", default=None, help="Path to config.ini")

    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser("search", help="Batch search and export CSV")
    search_parser.add_argument("--query", default=None, help="Search query override")

    doc_parser = subparsers.add_parser(
        "get-document", help="Fetch single document by UID"
    )
    doc_parser.add_argument("uid", help="WOS UID, e.g. WOS:001383068400007")

    subparsers.add_parser("wordcloud", help="Generate wordcloud images")

    args = parser.parse_args()

    if args.command == "search":
        downloader = WoSBatchDownloader(config_path=args.config)
        output_file = downloader.fetch_all_records(query=args.query)
        print(f"Saved records to: {output_file}")
        return

    if args.command == "get-document":
        client = WoSClient.from_config(config_path=args.config)
        data = client.get_document(args.uid)
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    if args.command == "wordcloud":
        files = generate_wordcloud(config_path=args.config)
        print(f"Generated {len(files)} files")
        for file in files:
            print(file)


if __name__ == "__main__":
    main()
