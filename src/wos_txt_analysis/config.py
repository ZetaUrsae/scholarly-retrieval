from __future__ import annotations

from configparser import ConfigParser
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AnalysisConfig:
    baseline_dir: Path
    evaluation_dir: Path
    baseline_merged_csv: Path
    evaluation_merged_csv: Path
    baseline_authors_csv: Path
    baseline_features_csv: Path
    evaluation_tracking_csv: Path
    stratified_analysis_csv: Path
    final_output_v1_csv: Path
    final_output_v2_csv: Path
    summary_report_v1: Path
    summary_report_v2: Path
    min_baseline_papers: int
    top_percent: float
    keyword_fields: tuple[str, ...]
    expected_baseline: int
    expected_evaluation: int


def load_config(config_path: Path) -> AnalysisConfig:
    parser = ConfigParser()
    parser.read(config_path, encoding="utf-8")

    root = config_path.parent.parent

    keyword_fields_raw = parser.get("analysis", "keyword_fields", fallback="DE,ID")
    keyword_fields = tuple(
        x.strip() for x in keyword_fields_raw.split(",") if x.strip()
    )

    return AnalysisConfig(
        baseline_dir=root / parser.get("input", "baseline_dir"),
        evaluation_dir=root / parser.get("input", "evaluation_dir"),
        baseline_merged_csv=root / parser.get("output", "baseline_merged_csv"),
        evaluation_merged_csv=root / parser.get("output", "evaluation_merged_csv"),
        baseline_authors_csv=root / parser.get("output", "baseline_authors_csv"),
        baseline_features_csv=root / parser.get("output", "baseline_features_csv"),
        evaluation_tracking_csv=root / parser.get("output", "evaluation_tracking_csv"),
        stratified_analysis_csv=root / parser.get("output", "stratified_analysis_csv"),
        final_output_v1_csv=root / parser.get("output", "final_output_v1_csv"),
        final_output_v2_csv=root / parser.get("output", "final_output_v2_csv"),
        summary_report_v1=root / parser.get("output", "summary_report_v1"),
        summary_report_v2=root / parser.get("output", "summary_report_v2"),
        min_baseline_papers=parser.getint(
            "analysis", "min_baseline_papers", fallback=2
        ),
        top_percent=parser.getfloat("analysis", "top_percent", fallback=0.2),
        keyword_fields=keyword_fields,
        expected_baseline=parser.getint(
            "analysis", "expected_baseline", fallback=3409
        ),
        expected_evaluation=parser.getint(
            "analysis", "expected_evaluation", fallback=9267
        ),
    )
