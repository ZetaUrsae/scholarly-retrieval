# Project Structure

## Top Level

- `configs/`: Runtime configuration.
- `data/raw/`: Original Web of Science txt exports.
- `data/processed/`: Intermediate and final CSV outputs.
- `docs/`: Project documentation for research design and output interpretation.
- `outputs/reports/`: Generated markdown reports.
- `scripts/`: Command-line entry scripts.
- `src/wos_txt_analysis/`: Reusable Python package.
- `tests/`: Minimal regression tests.

## Source Package

- `parser.py`: WoS txt parsing logic, including tagged plain-text parsing and tab-delimited txt loading support.
- `config.py`: Configuration dataclass and `config.ini` loader.
- `scholar_pipeline.py`: End-to-end bibliometric pipeline for scholar selection, feature construction, labeling, reporting, and output generation.
- `__init__.py`: Package metadata.

## Analysis Chains

### V1 Chain

Purpose: preserve the original baseline modeling definition for backward comparison.

Outputs:

- `data/processed/final_scholar_potential.csv`
- `outputs/reports/summary_report.md`

Key definitions:

- Topic novelty by baseline keyword rarity (`topic_novelty_idf_v1`)
- High-potential label by raw evaluation-period average citations (`high_potential_label_v1`)

### V2 Chain

Purpose: provide the improved, fairness-aware and forward-looking comparison chain.

Outputs:

- `data/processed/final_scholar_potential_v2.csv`
- `data/processed/stratified_analysis_v2.csv`
- `outputs/reports/summary_report_v2.md`

Key definitions:

- Forward-looking topic novelty (`topic_novelty_forward_v2`)
- Year-journal normalized high-potential label (`high_potential_label_v2`), applied only to scholars with evaluation-period papers and defined by the top 20% after within-year, within-journal standardization
- Expanded collaboration features

## Single Entry Point

Run `scripts/run_analysis.py` to regenerate both V1 and V2 outputs in one pass.
