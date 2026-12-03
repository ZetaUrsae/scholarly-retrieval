# Research Design

## Background

This project supports a bibliometric study in remote sensing. The practical goal is to identify high-potential young scholars and provide evidence for subject services in university libraries.

Core question:

Can early structural signals of scholars, especially social capital and intellectual originality, predict later high impact?

## Data Scope

Source: manually exported Web of Science full-record txt data from three top remote sensing journals.

Journals:

- Remote Sensing of Environment
- IEEE Transactions on Geoscience and Remote Sensing
- ISPRS Journal of Photogrammetry and Remote Sensing

Time windows:

- Baseline period: 2015-2017 articles, expected 3409 records
- Evaluation period: 2020-2023 articles, expected 9267 records

## Scholar Selection

A scholar enters the candidate pool if all of the following hold:

- appears as first author or corresponding author in the baseline period
- has at least 2 baseline papers
- scholar identity is represented as normalized `name + organization`

## Feature Design

### Social Capital Features

- `collaborator_network_size_v1`: number of unique collaborators in the baseline period
- `collaborator_growth_trend_v2`: slope of collaborator breadth across baseline years
- `repeated_collaborator_count_v2`: count of collaborators appearing in at least 2 baseline papers
- `institution_diversity_v2`: number of unique collaborator institutions

### Intellectual Originality Features

- `topic_novelty_idf_v1`: baseline keyword rarity based on inverse document frequency
- `topic_novelty_forward_v2`: average evaluation-period popularity of baseline keywords, used as a forward-looking novelty proxy

## Label Design

### V1 Label

`high_potential_label_v1` is derived from evaluation-period average citations per scholar. Only scholars with evaluation-period papers participate in the top-20% thresholding.

### V2 Label

`high_potential_label_v2` is derived only among scholars with evaluation-period papers. Citation scores are standardized within the same publication year and journal, then aggregated to scholar level, and the top 20% are labeled as high potential.

## Stratified Analysis

Selected scholars are split into two groups:

- `2_papers_group`
- `3plus_papers_group`

For each group, the pipeline reports:

- group size
- high-potential scholar counts
- feature means
- feature correlations with the V2 label
