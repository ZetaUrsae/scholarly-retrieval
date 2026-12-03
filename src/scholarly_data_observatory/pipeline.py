"""Command-line pipeline implementation shared by script and console entry."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import get_adapter, list_adapters
from .intermediate import write_intermediate
from .vosviewer import csv_to_vosviewer_txt


def project_root() -> Path:
    """Locate the project root relative to this installed package."""
    return Path(__file__).resolve().parents[2]


def cmd_ingest(args: argparse.Namespace, root: Path) -> int:
    adapter = get_adapter(args.source)
    records = adapter.load([Path(p) for p in args.input])
    if not records:
        print(f"No records loaded from {args.input}", file=sys.stderr)
        return 1
    output = write_intermediate(records, root / args.output)
    print(f"Wrote {len(records)} canonical records to {output}")
    return 0


def cmd_analyze(args: argparse.Namespace, root: Path) -> int:
    from wos_txt_analysis.config import load_config
    from wos_txt_analysis.scholar_pipeline import run_pipeline

    config = load_config(root / "configs" / "analysis.ini")
    summary = run_pipeline(config)
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


def cmd_vosviewer(args: argparse.Namespace, root: Path) -> int:
    from pathlib import Path as _Path

    input_csv = _Path(args.input)
    if not input_csv.is_absolute():
        input_csv = root / input_csv
    output_txt = _Path(args.output)
    if not output_txt.is_absolute():
        output_txt = root / output_txt

    summary = csv_to_vosviewer_txt(
        input_csv, output_txt, keyword_column=args.keyword_column
    )
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


def cmd_sources(_: argparse.Namespace, root: Path) -> int:
    for name in list_adapters():
        print(name)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scholarly Data Observatory")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Convert a source export to the canonical table")
    ingest.add_argument("--source", required=True, help="Source adapter name")
    ingest.add_argument("--input", nargs="+", required=True, help="Files or directories")
    ingest.add_argument(
        "--output",
        default="data/interim/canonical.csv",
        help="Output CSV path relative to project root",
    )
    ingest.set_defaults(func=cmd_ingest)

    analyze = sub.add_parser("analyze", help="Run the scholar-potential analysis")
    analyze.set_defaults(func=cmd_analyze)

    vosviewer = sub.add_parser(
        "vosviewer", help="Convert an API CSV to VOSviewer WoS tagged text"
    )
    vosviewer.add_argument(
        "--input",
        default="data/raw/api/Remote_Sensing.csv",
        help="Input API CSV path relative to project root",
    )
    vosviewer.add_argument(
        "--output",
        default="data/interim/vosviewer_keywords.txt",
        help="Output tagged txt path relative to project root",
    )
    vosviewer.add_argument(
        "--keyword-column",
        default="AuthorKeywords",
        help="CSV column to write as DE author keywords",
    )
    vosviewer.set_defaults(func=cmd_vosviewer)

    sources = sub.add_parser("sources", help="List registered source adapters")
    sources.set_defaults(func=cmd_sources)
    return parser


def run_main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args, project_root())
