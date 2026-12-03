from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from wos_txt_analysis.config import AnalysisConfig
from wos_txt_analysis.parser import parse_wos_txt, records_to_dataframe

AUTHOR_COLUMNS = [
    "AF",
    "Author Full Names",
    "Authors",
    "AU",
]

ORG_COLUMNS = [
    "C1",
    "Addresses",
    "Organizations-Enhanced",
    "RP",
    "Reprint Addresses",
]

KEYWORD_COLUMNS = [
    "DE",
    "ID",
    "Author Keywords",
    "Keywords Plus",
]

CITATION_COLUMNS = [
    "TC",
    "Times Cited, WoS Core",
    "Times Cited, All Databases",
    "Times Cited",
]

YEAR_COLUMNS = ["PY", "Publication Year"]

JOURNAL_COLUMNS = ["SO", "Source title", "Source Title"]

DOCTYPE_COLUMNS = [
    "DT",
    "Document Type",
]


@dataclass(frozen=True)
class ScholarOccurrence:
    scholar_id: str
    scholar_name: str
    scholar_org: str
    paper_id: str
    paper_year: int | None
    collaborator_names: tuple[str, ...]
    collaborator_orgs: tuple[str, ...]
    paper_keywords: tuple[str, ...]


def _normalize_text(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"\s+", " ", value)
    return value


def _safe_string(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value).strip()


def _split_semicolon_values(value: str) -> list[str]:
    if not value:
        return []
    parts = [x.strip() for x in value.split(";")]
    return [x for x in parts if x]


def _first_existing_value(row: pd.Series, candidates: list[str]) -> str:
    for col in candidates:
        if col in row.index:
            text = _safe_string(row[col])
            if text:
                return text
    return ""


def _extract_authors(row: pd.Series) -> list[str]:
    authors_raw = _first_existing_value(row, AUTHOR_COLUMNS)
    if not authors_raw:
        return []
    return [_normalize_text(x) for x in _split_semicolon_values(authors_raw)]


def _extract_keywords(row: pd.Series, keyword_fields: tuple[str, ...]) -> list[str]:
    keys: set[str] = set()

    field_candidates = list(keyword_fields)
    for col in KEYWORD_COLUMNS:
        if col not in field_candidates:
            field_candidates.append(col)

    for col in field_candidates:
        if col not in row.index:
            continue
        raw = _safe_string(row[col])
        if not raw:
            continue
        for item in _split_semicolon_values(raw):
            normalized = _normalize_text(item)
            if normalized:
                keys.add(normalized)

    return sorted(keys)


def _extract_name_org_map(c1_value: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    if not c1_value:
        return mapping

    pattern = re.compile(r"\[([^\]]+)\]\s*([^\[]+?)(?=(?:\s*\[[^\]]+\])|$)")
    for match in pattern.finditer(c1_value):
        names_part = match.group(1)
        org_part = match.group(2)
        org = _normalize_text(org_part.split(",")[0])
        for name in _split_semicolon_values(names_part):
            n = _normalize_text(name)
            if n and org:
                mapping[n] = org
    return mapping


def _guess_org(row: pd.Series, fallback_map: dict[str, str], author_name: str) -> str:
    if author_name in fallback_map and fallback_map[author_name]:
        return fallback_map[author_name]

    org_raw = _first_existing_value(row, ORG_COLUMNS)
    if not org_raw:
        return "unknown_org"

    if "[" in org_raw and "]" in org_raw:
        # In tagged WoS, this often means a name-address mapping. Try a generic parse.
        parsed = _extract_name_org_map(org_raw)
        if author_name in parsed and parsed[author_name]:
            return parsed[author_name]

    return _normalize_text(org_raw.split(";")[0].split(",")[0]) or "unknown_org"


def _extract_corresponding_authors(row: pd.Series) -> set[str]:
    names: set[str] = set()

    rp_raw = _first_existing_value(
        row, ["RP", "Reprint Addresses", "Correspondence Address"]
    )
    if not rp_raw:
        return names

    bracket_names = re.findall(r"\[([^\]]+)\]", rp_raw)
    for chunk in bracket_names:
        for n in _split_semicolon_values(chunk):
            normalized = _normalize_text(n)
            if normalized:
                names.add(normalized)

    # Fallback pattern for lines like: Wang L (reprint author), Univ...
    if not names:
        for segment in _split_semicolon_values(rp_raw):
            candidate = segment.split("(")[0].strip()
            if "," in candidate:
                normalized = _normalize_text(candidate)
                if normalized:
                    names.add(normalized)

    return names


def _extract_paper_id(row: pd.Series, default_index: int, period: str) -> str:
    for col in ["UT", "Accession Number", "DI", "DOI"]:
        if col in row.index:
            value = _safe_string(row[col])
            if value:
                return value
    return f"{period}_{default_index}"


def _extract_citation_count(row: pd.Series) -> float:
    value = _first_existing_value(row, CITATION_COLUMNS)
    if not value:
        return 0.0
    match = re.search(r"-?\d+(?:\.\d+)?", value)
    if not match:
        return 0.0
    return float(match.group(0))


def _extract_year(row: pd.Series) -> int | None:
    value = _first_existing_value(row, YEAR_COLUMNS)
    if not value:
        return None
    match = re.search(r"\d{4}", value)
    if not match:
        return None
    return int(match.group(0))


def _extract_journal(row: pd.Series) -> str:
    journal = _first_existing_value(row, JOURNAL_COLUMNS)
    if not journal:
        return "unknown_journal"
    return _normalize_text(journal)


def _is_article(row: pd.Series) -> bool:
    dt = _first_existing_value(row, DOCTYPE_COLUMNS)
    if not dt:
        return True
    return "article" in _normalize_text(dt)


def read_period_txt_directory(input_dir: Path, period: str) -> pd.DataFrame:
    txt_files = sorted(input_dir.rglob("*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No .txt files found under: {input_dir}")

    frames: list[pd.DataFrame] = []
    for txt_path in txt_files:
        with txt_path.open("r", encoding="utf-8", errors="ignore") as f:
            first_line = f.readline()

        if "\t" in first_line:
            df = pd.read_csv(
                txt_path, sep="\t", dtype=str, encoding="utf-8", on_bad_lines="skip"
            )
        else:
            records = parse_wos_txt(txt_path)
            df = records_to_dataframe(records)

        if df.empty:
            continue

        df = df.copy()
        df["source_period"] = period
        df["source_file"] = txt_path.name
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True)


def build_baseline_occurrences(
    df_baseline: pd.DataFrame, keyword_fields: tuple[str, ...]
) -> pd.DataFrame:
    rows: list[ScholarOccurrence] = []

    for i, row in df_baseline.iterrows():
        if not _is_article(row):
            continue

        authors = _extract_authors(row)
        if not authors:
            continue

        first_author = authors[0]
        corr_authors = _extract_corresponding_authors(row)
        paper_id = _extract_paper_id(row, i, "baseline")
        paper_year = _extract_year(row)
        keywords = tuple(_extract_keywords(row, keyword_fields))

        c1_raw = _first_existing_value(row, ["C1", "Addresses"])
        name_org_map = _extract_name_org_map(c1_raw)

        target_names = {first_author} | corr_authors
        for target_name in target_names:
            org = _guess_org(row, name_org_map, target_name)
            scholar_id = f"{target_name}||{org}"

            collaborators = sorted({a for a in authors if a != target_name})
            collaborator_orgs = sorted(
                {
                    _guess_org(row, name_org_map, collaborator)
                    for collaborator in collaborators
                }
            )
            rows.append(
                ScholarOccurrence(
                    scholar_id=scholar_id,
                    scholar_name=target_name,
                    scholar_org=org,
                    paper_id=paper_id,
                    paper_year=paper_year,
                    collaborator_names=tuple(collaborators),
                    collaborator_orgs=tuple(collaborator_orgs),
                    paper_keywords=keywords,
                )
            )

    out = pd.DataFrame([r.__dict__ for r in rows])
    return out


def select_emerging_active_scholars(
    occurrence_df: pd.DataFrame, min_papers: int
) -> pd.DataFrame:
    if occurrence_df.empty:
        return pd.DataFrame(
            columns=["scholar_id", "scholar_name", "scholar_org", "baseline_papers"]
        )

    grouped = (
        occurrence_df.groupby(
            ["scholar_id", "scholar_name", "scholar_org"], as_index=False
        )["paper_id"]
        .nunique()
        .rename(columns={"paper_id": "baseline_papers"})
    )
    return grouped[grouped["baseline_papers"] >= min_papers].reset_index(drop=True)


def _build_keyword_idf(occurrence_df: pd.DataFrame) -> tuple[dict[str, float], int]:
    per_paper_keywords = occurrence_df.groupby("paper_id", as_index=False)[
        "paper_keywords"
    ].first()

    n_docs = len(per_paper_keywords)
    keyword_doc_count: dict[str, int] = {}

    for _, row in per_paper_keywords.iterrows():
        kws = set(row["paper_keywords"])
        for kw in kws:
            keyword_doc_count[kw] = keyword_doc_count.get(kw, 0) + 1

    idf: dict[str, float] = {}
    for kw, doc_count in keyword_doc_count.items():
        idf[kw] = -math.log((doc_count + 1) / (n_docs + 1))

    return idf, n_docs


def _compute_yearly_trend_slope(year_counts: dict[int, int]) -> float:
    if len(year_counts) < 2:
        return 0.0

    years = sorted(year_counts)
    values = [float(year_counts[y]) for y in years]
    x_mean = sum(years) / len(years)
    y_mean = sum(values) / len(values)
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(years, values))
    denominator = sum((x - x_mean) ** 2 for x in years)
    if denominator == 0:
        return 0.0
    return numerator / denominator


def _build_evaluation_keyword_popularity(
    df_evaluation: pd.DataFrame, keyword_fields: tuple[str, ...]
) -> dict[str, float]:
    paper_keywords: list[set[str]] = []
    for _, row in df_evaluation.iterrows():
        if not _is_article(row):
            continue
        kws = set(_extract_keywords(row, keyword_fields))
        paper_keywords.append(kws)

    n_docs = len(paper_keywords)
    if n_docs == 0:
        return {}

    doc_count: dict[str, int] = {}
    for kws in paper_keywords:
        for kw in kws:
            doc_count[kw] = doc_count.get(kw, 0) + 1

    return {kw: cnt / n_docs for kw, cnt in doc_count.items()}


def compute_early_features_v2(
    occurrence_df: pd.DataFrame,
    selected_df: pd.DataFrame,
    df_evaluation: pd.DataFrame,
    keyword_fields: tuple[str, ...],
) -> pd.DataFrame:
    if selected_df.empty:
        return pd.DataFrame(
            columns=[
                "scholar_id",
                "collaborator_network_size_v1",
                "collaborator_growth_trend_v2",
                "repeated_collaborator_count_v2",
                "institution_diversity_v2",
                "topic_novelty_idf_v1",
                "topic_novelty_forward_v2",
            ]
        )

    scoped = occurrence_df.merge(
        selected_df[["scholar_id"]], on="scholar_id", how="inner"
    )
    idf_map, _ = _build_keyword_idf(occurrence_df)
    eval_kw_pop = _build_evaluation_keyword_popularity(df_evaluation, keyword_fields)

    feature_rows: list[dict[str, object]] = []

    for scholar_id, sub in scoped.groupby("scholar_id"):
        collaborator_set: set[str] = set()
        collaborator_counter: Counter[str] = Counter()
        collaborator_org_set: set[str] = set()
        novelty_idf_values: list[float] = []
        baseline_kw_union: set[str] = set()
        yearly_collaborator_sets: dict[int, set[str]] = {}

        for _, row in sub.iterrows():
            collaborator_names = list(row["collaborator_names"])
            collaborator_set.update(collaborator_names)
            collaborator_counter.update(collaborator_names)

            collaborator_orgs = [x for x in row["collaborator_orgs"] if x]
            collaborator_org_set.update(
                {org for org in collaborator_orgs if org != "unknown_org"}
            )

            paper_year = row["paper_year"]
            if paper_year is not None and not pd.isna(paper_year):
                year = int(paper_year)
                yearly_collaborator_sets.setdefault(year, set()).update(
                    collaborator_names
                )

            kws = tuple(row["paper_keywords"])
            baseline_kw_union.update(kws)
            if kws:
                novelty_idf_values.append(
                    sum(idf_map.get(k, 0.0) for k in kws) / len(kws)
                )

        repeated_collaborator_count = int(
            sum(1 for _, cnt in collaborator_counter.items() if cnt >= 2)
        )
        year_counts = {y: len(v) for y, v in yearly_collaborator_sets.items()}
        collaborator_growth_trend = float(_compute_yearly_trend_slope(year_counts))

        if baseline_kw_union:
            topic_novelty_forward_v2 = float(
                sum(eval_kw_pop.get(k, 0.0) for k in baseline_kw_union)
                / len(baseline_kw_union)
            )
        else:
            topic_novelty_forward_v2 = 0.0

        feature_rows.append(
            {
                "scholar_id": scholar_id,
                "collaborator_network_size_v1": int(len(collaborator_set)),
                "collaborator_growth_trend_v2": collaborator_growth_trend,
                "repeated_collaborator_count_v2": repeated_collaborator_count,
                "institution_diversity_v2": int(len(collaborator_org_set)),
                "topic_novelty_idf_v1": float(
                    sum(novelty_idf_values) / len(novelty_idf_values)
                )
                if novelty_idf_values
                else 0.0,
                "topic_novelty_forward_v2": topic_novelty_forward_v2,
            }
        )

    return pd.DataFrame(feature_rows)


def compute_early_features(
    occurrence_df: pd.DataFrame, selected_df: pd.DataFrame
) -> pd.DataFrame:
    # Backward-compatible wrapper for existing tests and old outputs.
    empty_eval = pd.DataFrame(columns=[])
    out = compute_early_features_v2(
        occurrence_df,
        selected_df,
        empty_eval,
        keyword_fields=("DE", "ID"),
    )
    if out.empty:
        return pd.DataFrame(
            columns=["scholar_id", "collaborator_network_size", "topic_novelty"]
        )
    return out[
        ["scholar_id", "collaborator_network_size_v1", "topic_novelty_idf_v1"]
    ].rename(
        columns={
            "collaborator_network_size_v1": "collaborator_network_size",
            "topic_novelty_idf_v1": "topic_novelty",
        }
    )


def _extract_eval_occurrences(df_evaluation: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for i, row in df_evaluation.iterrows():
        if not _is_article(row):
            continue

        authors = _extract_authors(row)
        if not authors:
            continue

        first_author = authors[0]
        corr_authors = _extract_corresponding_authors(row)
        target_names = {first_author} | corr_authors

        c1_raw = _first_existing_value(row, ["C1", "Addresses"])
        name_org_map = _extract_name_org_map(c1_raw)

        paper_id = _extract_paper_id(row, i, "evaluation")
        paper_year = _extract_year(row)
        journal = _extract_journal(row)
        citation = _extract_citation_count(row)

        for target_name in target_names:
            org = _guess_org(row, name_org_map, target_name)
            scholar_id = f"{target_name}||{org}"
            rows.append(
                {
                    "scholar_id": scholar_id,
                    "paper_id": paper_id,
                    "paper_year": paper_year,
                    "journal": journal,
                    "citation_count": citation,
                }
            )

    return pd.DataFrame(rows)


def evaluate_high_potential_dual(
    selected_df: pd.DataFrame,
    df_evaluation: pd.DataFrame,
    top_percent: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    eval_occ = _extract_eval_occurrences(df_evaluation)

    if eval_occ.empty or selected_df.empty:
        empty_tracking = pd.DataFrame(
            columns=[
                "scholar_id",
                "evaluation_papers",
                "avg_citations_v1",
                "avg_citations_norm_v2",
            ]
        )
        empty_labels = (
            selected_df[["scholar_id"]].copy()
            if not selected_df.empty
            else pd.DataFrame(columns=["scholar_id"])
        )
        empty_labels["high_potential_label_v1"] = 0
        empty_labels["high_potential_label_v2"] = 0
        return empty_tracking, empty_labels

    scoped = eval_occ.merge(selected_df[["scholar_id"]], on="scholar_id", how="inner")

    def _zscore(series: pd.Series) -> pd.Series:
        std = float(series.std(ddof=0))
        if std == 0.0 or pd.isna(std):
            return pd.Series([0.0] * len(series), index=series.index)
        mean = float(series.mean())
        return (series - mean) / std

    scoped = scoped.copy()
    scoped["citation_norm_v2"] = scoped.groupby(["paper_year", "journal"])[
        "citation_count"
    ].transform(_zscore)

    tracking = scoped.groupby("scholar_id", as_index=False).agg(
        evaluation_papers=("paper_id", "nunique"),
        avg_citations_v1=("citation_count", "mean"),
        avg_citations_norm_v2=("citation_norm_v2", "mean"),
    )

    score_df = selected_df[["scholar_id"]].merge(tracking, on="scholar_id", how="left")
    score_df["evaluation_papers"] = score_df["evaluation_papers"].fillna(0).astype(int)
    score_df["avg_citations_v1"] = score_df["avg_citations_v1"].fillna(0.0)
    score_df["avg_citations_norm_v2"] = score_df["avg_citations_norm_v2"].fillna(0.0)

    q = max(0.0, min(1.0, 1 - top_percent))
    eligible_mask = score_df["evaluation_papers"] > 0
    eligible_v1 = score_df.loc[eligible_mask, "avg_citations_v1"]
    eligible_v2 = score_df.loc[eligible_mask, "avg_citations_norm_v2"]

    if eligible_v1.empty:
        score_df["high_potential_label_v1"] = 0
    else:
        threshold_v1 = eligible_v1.quantile(q)
        score_df["high_potential_label_v1"] = (
            eligible_mask & (score_df["avg_citations_v1"] >= threshold_v1)
        ).astype(int)

    if eligible_v2.empty:
        score_df["high_potential_label_v2"] = 0
    else:
        threshold_v2 = eligible_v2.quantile(q)
        score_df["high_potential_label_v2"] = (
            eligible_mask & (score_df["avg_citations_norm_v2"] >= threshold_v2)
        ).astype(int)

    return tracking, score_df[
        [
            "scholar_id",
            "high_potential_label_v1",
            "high_potential_label_v2",
            "avg_citations_v1",
            "avg_citations_norm_v2",
            "evaluation_papers",
        ]
    ]


def evaluate_high_potential(
    selected_df: pd.DataFrame,
    df_evaluation: pd.DataFrame,
    top_percent: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Backward-compatible wrapper for existing tests and old outputs.
    tracking_v2, labels_v2 = evaluate_high_potential_dual(
        selected_df, df_evaluation, top_percent
    )
    tracking = tracking_v2.rename(columns={"avg_citations_v1": "avg_citations"})[
        ["scholar_id", "evaluation_papers", "avg_citations"]
    ]
    labels = labels_v2.rename(
        columns={"high_potential_label_v1": "high_potential_label"}
    )[["scholar_id", "high_potential_label"]]
    return tracking, labels


def _safe_corr(df: pd.DataFrame, x_col: str, y_col: str) -> float:
    if x_col not in df.columns or y_col not in df.columns or df.empty:
        return 0.0
    valid = df[[x_col, y_col]].dropna()
    if len(valid) < 2:
        return 0.0
    if valid[x_col].nunique() < 2 or valid[y_col].nunique() < 2:
        return 0.0
    corr = valid[x_col].corr(valid[y_col])
    if pd.isna(corr):
        return 0.0
    return float(corr)


def _build_stratified_summary(final_v2: pd.DataFrame) -> pd.DataFrame:
    if final_v2.empty:
        return pd.DataFrame(
            columns=[
                "group",
                "n_scholars",
                "high_potential_v1_count",
                "high_potential_v2_count",
                "mean_collaborator_network_size_v1",
                "mean_collaborator_growth_trend_v2",
                "mean_repeated_collaborator_count_v2",
                "mean_institution_diversity_v2",
                "mean_topic_novelty_idf_v1",
                "mean_topic_novelty_forward_v2",
                "corr_collaborator_network_size_v1_with_label_v2",
                "corr_collaborator_growth_trend_v2_with_label_v2",
                "corr_repeated_collaborator_count_v2_with_label_v2",
                "corr_institution_diversity_v2_with_label_v2",
                "corr_topic_novelty_idf_v1_with_label_v2",
                "corr_topic_novelty_forward_v2_with_label_v2",
            ]
        )

    rows: list[dict[str, object]] = []
    groups = {
        "2_papers_group": final_v2[final_v2["baseline_papers"] == 2],
        "3plus_papers_group": final_v2[final_v2["baseline_papers"] >= 3],
    }

    for group_name, gdf in groups.items():
        rows.append(
            {
                "group": group_name,
                "n_scholars": int(len(gdf)),
                "high_potential_v1_count": int(gdf["high_potential_label_v1"].sum())
                if not gdf.empty
                else 0,
                "high_potential_v2_count": int(gdf["high_potential_label_v2"].sum())
                if not gdf.empty
                else 0,
                "mean_collaborator_network_size_v1": float(
                    gdf["collaborator_network_size_v1"].mean()
                )
                if not gdf.empty
                else 0.0,
                "mean_collaborator_growth_trend_v2": float(
                    gdf["collaborator_growth_trend_v2"].mean()
                )
                if not gdf.empty
                else 0.0,
                "mean_repeated_collaborator_count_v2": float(
                    gdf["repeated_collaborator_count_v2"].mean()
                )
                if not gdf.empty
                else 0.0,
                "mean_institution_diversity_v2": float(
                    gdf["institution_diversity_v2"].mean()
                )
                if not gdf.empty
                else 0.0,
                "mean_topic_novelty_idf_v1": float(gdf["topic_novelty_idf_v1"].mean())
                if not gdf.empty
                else 0.0,
                "mean_topic_novelty_forward_v2": float(
                    gdf["topic_novelty_forward_v2"].mean()
                )
                if not gdf.empty
                else 0.0,
                "corr_collaborator_network_size_v1_with_label_v2": _safe_corr(
                    gdf, "collaborator_network_size_v1", "high_potential_label_v2"
                ),
                "corr_collaborator_growth_trend_v2_with_label_v2": _safe_corr(
                    gdf, "collaborator_growth_trend_v2", "high_potential_label_v2"
                ),
                "corr_repeated_collaborator_count_v2_with_label_v2": _safe_corr(
                    gdf, "repeated_collaborator_count_v2", "high_potential_label_v2"
                ),
                "corr_institution_diversity_v2_with_label_v2": _safe_corr(
                    gdf, "institution_diversity_v2", "high_potential_label_v2"
                ),
                "corr_topic_novelty_idf_v1_with_label_v2": _safe_corr(
                    gdf, "topic_novelty_idf_v1", "high_potential_label_v2"
                ),
                "corr_topic_novelty_forward_v2_with_label_v2": _safe_corr(
                    gdf, "topic_novelty_forward_v2", "high_potential_label_v2"
                ),
            }
        )

    return pd.DataFrame(rows)


def _build_report_v2(
    report_path: Path,
    baseline_count: int,
    evaluation_count: int,
    final_v2: pd.DataFrame,
    stratified_df: pd.DataFrame,
    anomaly_notes: list[str],
) -> None:
    feature_cols = [
        "collaborator_network_size_v1",
        "collaborator_growth_trend_v2",
        "repeated_collaborator_count_v2",
        "institution_diversity_v2",
        "topic_novelty_idf_v1",
        "topic_novelty_forward_v2",
    ]

    corr_rows: list[tuple[str, float, float, float]] = []
    for col in feature_cols:
        c1 = _safe_corr(final_v2, col, "high_potential_label_v1")
        c2 = _safe_corr(final_v2, col, "high_potential_label_v2")
        corr_rows.append((col, c1, c2, c2 - c1))

    topic_old = _safe_corr(final_v2, "topic_novelty_idf_v1", "high_potential_label_v2")
    topic_new = _safe_corr(
        final_v2, "topic_novelty_forward_v2", "high_potential_label_v2"
    )
    topic_improve = topic_new - topic_old

    social_old = _safe_corr(
        final_v2, "collaborator_network_size_v1", "high_potential_label_v2"
    )
    social_new = max(
        _safe_corr(final_v2, "collaborator_growth_trend_v2", "high_potential_label_v2"),
        _safe_corr(
            final_v2, "repeated_collaborator_count_v2", "high_potential_label_v2"
        ),
        _safe_corr(final_v2, "institution_diversity_v2", "high_potential_label_v2"),
    )

    lines: list[str] = [
        "# Scholar Potential Analysis Summary V2",
        "",
        "## Overview",
        "",
        f"- Baseline records merged: {baseline_count}",
        f"- Evaluation records merged: {evaluation_count}",
        f"- Emerging active scholars: {len(final_v2)}",
        f"- High-potential scholars (v1 label): {int(final_v2['high_potential_label_v1'].sum())}",
        f"- High-potential scholars (v2 label): {int(final_v2['high_potential_label_v2'].sum())}",
        "",
        "## Correlation Comparison",
        "",
        "| feature | corr_with_label_v1 | corr_with_label_v2 | delta_v2_minus_v1 |",
        "| --- | ---: | ---: | ---: |",
    ]

    for col, c1, c2, d in corr_rows:
        lines.append(f"| {col} | {c1:.6f} | {c2:.6f} | {d:.6f} |")

    lines.extend(
        [
            "",
            "## Stratified Analysis",
            "",
            "| group | n_scholars | high_potential_v2_count | mean_collaborator_network_size_v1 | mean_topic_novelty_forward_v2 | corr_collaborator_network_size_v1_with_label_v2 | corr_topic_novelty_forward_v2_with_label_v2 |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for _, row in stratified_df.iterrows():
        lines.append(
            "| "
            f"{row['group']} | {int(row['n_scholars'])} | {int(row['high_potential_v2_count'])} | "
            f"{float(row['mean_collaborator_network_size_v1']):.4f} | "
            f"{float(row['mean_topic_novelty_forward_v2']):.6f} | "
            f"{float(row['corr_collaborator_network_size_v1_with_label_v2']):.6f} | "
            f"{float(row['corr_topic_novelty_forward_v2_with_label_v2']):.6f} |"
        )

    lines.extend(["", "## Data Anomalies", ""])
    if anomaly_notes:
        lines.extend([f"- {n}" for n in anomaly_notes])
    else:
        lines.append("- No obvious data anomalies detected in this run.")

    lines.extend(
        [
            "",
            "## Analysis Conclusion",
            "",
            "1. 改进后哪些特征提升：",
            f"前瞻性主题新颖度（topic_novelty_forward_v2）相对旧版主题新颖度在同一 v2 标签下的相关性改进为 {topic_improve:.6f}。若该值为正，说明改进有效；若接近 0 或为负，说明提升有限。",
            "2. 社会资本 vs 智力独创性：",
            f"在本次结果中，社会资本相关指标（协作网络类）最高相关性约为 {social_new:.6f}，旧版协作规模为 {social_old:.6f}；主题独创性（前瞻性新颖度）相关性为 {topic_new:.6f}。据此可比较哪一类信号更强。",
            "3. 2篇组与3篇及以上组差异：",
            "分层表显示了两个组的特征均值和与 v2 标签的相关性，可直接观察是否存在结构性差异（例如高产组是否在协作网络或新颖度上更有优势）。",
            "4. 对高校图书馆学科服务启示：",
            "可将前瞻性主题新颖度与协作网络指标联合用于青年学者前瞻识别，服务于重点学科跟踪、潜力团队画像与资源前置配置。",
            "5. 局限性：",
            "作者消歧仍基于姓名+机构字符串规则，存在同名同机构歧义；引用标准化仅在年-刊内进行，仍受文献类型和数据库覆盖差异影响；相关性不代表因果关系。",
        ]
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_pipeline(config: AnalysisConfig) -> dict[str, int]:
    expected_baseline = config.expected_baseline
    expected_evaluation = config.expected_evaluation

    baseline_df = read_period_txt_directory(config.baseline_dir, "baseline")
    evaluation_df = read_period_txt_directory(config.evaluation_dir, "evaluation")

    if (
        len(baseline_df) != expected_baseline
        or len(evaluation_df) != expected_evaluation
    ):
        raise ValueError(
            "Record count mismatch. "
            f"Baseline={len(baseline_df)} (expected {expected_baseline}), "
            f"Evaluation={len(evaluation_df)} (expected {expected_evaluation})."
        )

    config.baseline_merged_csv.parent.mkdir(parents=True, exist_ok=True)
    config.evaluation_merged_csv.parent.mkdir(parents=True, exist_ok=True)

    baseline_df.to_csv(config.baseline_merged_csv, index=False, encoding="utf-8-sig")
    evaluation_df.to_csv(
        config.evaluation_merged_csv, index=False, encoding="utf-8-sig"
    )

    baseline_occ = build_baseline_occurrences(baseline_df, config.keyword_fields)
    selected = select_emerging_active_scholars(baseline_occ, config.min_baseline_papers)
    features_v2 = compute_early_features_v2(
        baseline_occ, selected, evaluation_df, config.keyword_fields
    )
    tracking_v2, labels_v2 = evaluate_high_potential_dual(
        selected, evaluation_df, config.top_percent
    )

    baseline_author_out = selected.merge(features_v2, on="scholar_id", how="left")
    final_v2 = baseline_author_out.merge(labels_v2, on="scholar_id", how="left").fillna(
        {
            "collaborator_network_size_v1": 0,
            "collaborator_growth_trend_v2": 0.0,
            "repeated_collaborator_count_v2": 0,
            "institution_diversity_v2": 0,
            "topic_novelty_idf_v1": 0.0,
            "topic_novelty_forward_v2": 0.0,
            "high_potential_label_v1": 0,
            "high_potential_label_v2": 0,
            "avg_citations_v1": 0.0,
            "avg_citations_norm_v2": 0.0,
            "evaluation_papers": 0,
        }
    )
    final_v2["high_potential_label_v1"] = final_v2["high_potential_label_v1"].astype(
        int
    )
    final_v2["high_potential_label_v2"] = final_v2["high_potential_label_v2"].astype(
        int
    )

    final_v1 = final_v2[
        [
            "scholar_id",
            "scholar_name",
            "scholar_org",
            "baseline_papers",
            "collaborator_network_size_v1",
            "topic_novelty_idf_v1",
            "high_potential_label_v1",
        ]
    ].rename(
        columns={
            "collaborator_network_size_v1": "collaborator_network_size",
            "topic_novelty_idf_v1": "topic_novelty",
            "high_potential_label_v1": "high_potential_label",
        }
    )

    baseline_author_out.to_csv(
        config.baseline_authors_csv, index=False, encoding="utf-8-sig"
    )
    features_v2.to_csv(config.baseline_features_csv, index=False, encoding="utf-8-sig")
    evaluation_tracking_full = (
        selected[["scholar_id"]]
        .merge(
            labels_v2,
            on="scholar_id",
            how="left",
        )
        .fillna(
            {
                "high_potential_label_v1": 0,
                "high_potential_label_v2": 0,
                "avg_citations_v1": 0.0,
                "avg_citations_norm_v2": 0.0,
                "evaluation_papers": 0,
            }
        )
    )
    evaluation_tracking_full.to_csv(
        config.evaluation_tracking_csv,
        index=False,
        encoding="utf-8-sig",
    )
    final_v1.to_csv(config.final_output_v1_csv, index=False, encoding="utf-8-sig")
    final_v2.to_csv(config.final_output_v2_csv, index=False, encoding="utf-8-sig")

    high_potential_v1_count = int(final_v2["high_potential_label_v1"].sum())
    high_potential_v2_count = int(final_v2["high_potential_label_v2"].sum())

    unknown_org_count = int((baseline_occ["scholar_org"] == "unknown_org").sum())
    missing_keyword_occ_count = int(
        baseline_occ["paper_keywords"].apply(lambda x: len(x) == 0).sum()
    )
    eval_missing_year_count = int(
        _extract_eval_occurrences(evaluation_df)["paper_year"].isna().sum()
    )
    eval_unknown_journal_count = int(
        (_extract_eval_occurrences(evaluation_df)["journal"] == "unknown_journal").sum()
    )

    anomaly_notes: list[str] = []
    if unknown_org_count > 0:
        anomaly_notes.append(
            f"Baseline scholar occurrences with unknown_org: {unknown_org_count}."
        )
    if missing_keyword_occ_count > 0:
        anomaly_notes.append(
            f"Baseline occurrences with empty keyword set: {missing_keyword_occ_count}."
        )
    if eval_missing_year_count > 0:
        anomaly_notes.append(
            f"Evaluation occurrences missing publication year: {eval_missing_year_count}."
        )
    if eval_unknown_journal_count > 0:
        anomaly_notes.append(
            f"Evaluation occurrences with unknown_journal: {eval_unknown_journal_count}."
        )
    if high_potential_v2_count == 0:
        anomaly_notes.append("No high-potential scholars under v2 label.")
    if final_v2.empty:
        anomaly_notes.append("Final v2 output is empty.")

    corr_collab_v1 = _safe_corr(
        final_v2, "collaborator_network_size_v1", "high_potential_label_v1"
    )
    corr_novelty_v1 = _safe_corr(
        final_v2, "topic_novelty_idf_v1", "high_potential_label_v1"
    )

    summary_lines = [
        "# Scholar Potential Pipeline Summary",
        "",
        f"- Baseline records merged: {len(baseline_df)}",
        f"- Evaluation records merged: {len(evaluation_df)}",
        f"- Emerging active scholars (>= {config.min_baseline_papers} papers): {len(selected)}",
        f"- High-potential scholars (v1): {high_potential_v1_count}",
        "",
        "## Correlations With High-Potential Label (v1)",
        "",
        f"- collaborator_network_size vs high_potential_label: {corr_collab_v1:.6f}",
        f"- topic_novelty vs high_potential_label: {corr_novelty_v1:.6f}",
        "",
        "## Count Check",
        "",
        f"- Baseline count: {len(baseline_df)} (expected {expected_baseline}) -> PASS",
        f"- Evaluation count: {len(evaluation_df)} (expected {expected_evaluation}) -> PASS",
        "",
        "## Notes",
        "",
    ]

    if anomaly_notes:
        summary_lines.extend([f"- {note}" for note in anomaly_notes])
    else:
        summary_lines.append("- No obvious data anomalies detected in this run.")

    config.summary_report_v1.parent.mkdir(parents=True, exist_ok=True)
    config.summary_report_v1.write_text(
        "\n".join(summary_lines) + "\n", encoding="utf-8"
    )

    stratified_df = _build_stratified_summary(final_v2)
    stratified_df.to_csv(
        config.stratified_analysis_csv, index=False, encoding="utf-8-sig"
    )

    _build_report_v2(
        config.summary_report_v2,
        baseline_count=len(baseline_df),
        evaluation_count=len(evaluation_df),
        final_v2=final_v2,
        stratified_df=stratified_df,
        anomaly_notes=anomaly_notes,
    )

    return {
        "baseline_count": int(len(baseline_df)),
        "evaluation_count": int(len(evaluation_df)),
        "selected_scholars": int(len(selected)),
        "final_rows": int(len(final_v2)),
        "high_potential_count_v1": high_potential_v1_count,
        "high_potential_count_v2": high_potential_v2_count,
        "final_output_v2": str(config.final_output_v2_csv),
        "summary_report_v2": str(config.summary_report_v2),
    }
