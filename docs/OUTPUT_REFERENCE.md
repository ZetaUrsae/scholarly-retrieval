# Output Reference

## Core Intermediate Files

- `data/processed/baseline_merged.csv`: merged baseline-period article records.
- `data/processed/evaluation_merged.csv`: merged evaluation-period article records.
- `data/processed/baseline_emerging_active_scholars.csv`: selected candidate scholars after baseline screening.
- `data/processed/baseline_early_features.csv`: baseline scholar feature table containing old and new feature definitions.
- `data/processed/evaluation_tracking.csv`: evaluation-period tracking table with old and new labels plus citation scores.

## Final Analysis Files

- `data/processed/final_scholar_potential.csv`: V1 final table with original feature and label definitions.
- `data/processed/final_scholar_potential_v2.csv`: V2 comparison table with all old/new features and labels.
- `data/processed/stratified_analysis_v2.csv`: subgroup summary for the 2-paper and 3-plus-paper groups.

## Reports

- `outputs/reports/summary_report.md`: V1 summary report.
- `outputs/reports/summary_report_v2.md`: V2 comparison report.

## Key Columns In Final V2 Table

- `scholar_id`: normalized scholar identity using `name||organization`.
- `baseline_papers`: scholar publication count in the baseline period.
- `collaborator_network_size_v1`: original collaboration-size feature.
- `collaborator_growth_trend_v2`: collaboration growth trend across baseline years.
- `repeated_collaborator_count_v2`: repeated collaborator count.
- `institution_diversity_v2`: collaborator institution diversity.
- `topic_novelty_idf_v1`: original rarity-based novelty.
- `topic_novelty_forward_v2`: forward-looking novelty.
- `high_potential_label_v1`: original label.
- `high_potential_label_v2`: normalized label, assigned only among scholars with evaluation-period papers after within-year, within-journal citation standardization and top-20% ranking.
- `avg_citations_v1`: original scholar-level evaluation citation average.
- `avg_citations_norm_v2`: normalized scholar-level evaluation citation score.
- `evaluation_papers`: number of evaluation-period papers used for tracking.
