from __future__ import annotations

import sys
from pathlib import Path

# Make `src` importable for direct script execution.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from wos_txt_analysis.config import load_config  # noqa: E402
from wos_txt_analysis.scholar_pipeline import run_pipeline  # noqa: E402


def main() -> int:
    config = load_config(PROJECT_ROOT / "configs" / "analysis.ini")

    summary = run_pipeline(config)

    print(f"Baseline merged records: {summary['baseline_count']}")
    print(f"Evaluation merged records: {summary['evaluation_count']}")
    print(f"Selected scholars: {summary['selected_scholars']}")
    print(f"Final output rows: {summary['final_rows']}")
    print(f"High-potential scholars (v1): {summary['high_potential_count_v1']}")
    print(f"High-potential scholars (v2): {summary['high_potential_count_v2']}")
    print(f"Saved baseline merged CSV: {config.baseline_merged_csv}")
    print(f"Saved evaluation merged CSV: {config.evaluation_merged_csv}")
    print(f"Saved baseline authors CSV: {config.baseline_authors_csv}")
    print(f"Saved baseline features CSV: {config.baseline_features_csv}")
    print(f"Saved evaluation tracking CSV: {config.evaluation_tracking_csv}")
    print(f"Saved stratified analysis CSV: {config.stratified_analysis_csv}")
    print(f"Saved final output v1 CSV: {config.final_output_v1_csv}")
    print(f"Saved final output v2 CSV: {config.final_output_v2_csv}")
    print(f"Saved summary report v1: {config.summary_report_v1}")
    print(f"Saved summary report v2: {config.summary_report_v2}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
