from pathlib import Path

import pandas as pd
from wos_txt_analysis.scholar_pipeline import (
    compute_early_features,
    evaluate_high_potential,
    read_period_txt_directory,
    select_emerging_active_scholars,
)


def test_read_period_tab_delimited_txt(tmp_path: Path) -> None:
    data_dir = tmp_path / "baseline_2015_2017"
    data_dir.mkdir(parents=True)

    sample = (
        "Authors\tAddresses\tAuthor Keywords\tTimes Cited, WoS Core\tDocument Type\n"
        "Li, Ming; Wang, Lei\t[Li, Ming] Univ A; [Wang, Lei] Univ B\tremote sensing; cnn\t10\tArticle\n"
    )
    (data_dir / "sample.txt").write_text(sample, encoding="utf-8")

    df = read_period_txt_directory(data_dir, "baseline")

    assert len(df) == 1
    assert "source_period" in df.columns
    assert df.loc[0, "source_period"] == "baseline"


def test_select_and_label_pipeline_core() -> None:
    occurrence_df = pd.DataFrame(
        {
            "scholar_id": ["a||x", "a||x", "b||y"],
            "scholar_name": ["a", "a", "b"],
            "scholar_org": ["x", "x", "y"],
            "paper_id": ["p1", "p2", "p3"],
            "collaborator_names": [("c", "d"), ("d",), ("a",)],
            "collaborator_orgs": [("u", "v"), ("v",), ("x",)],
            "paper_year": [2015, 2016, 2015],
            "paper_keywords": [("k1", "k2"), ("k2",), ("k3",)],
        }
    )

    selected = select_emerging_active_scholars(occurrence_df, min_papers=2)
    assert len(selected) == 1
    assert selected.loc[0, "scholar_id"] == "a||x"

    features = compute_early_features(occurrence_df, selected)
    assert len(features) == 1
    assert int(features.loc[0, "collaborator_network_size"]) == 2

    eval_df = pd.DataFrame(
        {
            "Authors": ["a; c", "b; d"],
            "Addresses": ["[a] x", "[b] y"],
            "Times Cited, WoS Core": ["20", "2"],
            "Document Type": ["Article", "Article"],
        }
    )

    tracking, labels = evaluate_high_potential(selected, eval_df, top_percent=0.2)
    assert len(tracking) == 1
    assert len(labels) == 1
    assert labels.loc[0, "high_potential_label"] in (0, 1)
