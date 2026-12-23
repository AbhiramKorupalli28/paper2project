# Novelty Prediction Dataset Documentation

## Selected Primary Dataset
- **Name:** `M2L-Lab/Novelty-Reviewer-Dataset`
- **Paper:** *Novelty Reviewer: A Large-Scale Dataset and Model for Reviewer-Aligned Novelty Assessment* (`arXiv:2602.06054`)
- **License:** CC BY-NC 4.0
- **Source:** Hugging Face Hub (`https://huggingface.co/datasets/M2L-Lab/Novelty-Reviewer-Dataset`)
- **Venues & Years:** ICLR 2022–2025, NeurIPS 2022–2025 (37,899 total submissions, 102,021 official peer reviews)

## Local Shard Audited
- **File:** `data/test-00000-of-00002.parquet` (5,000 real peer-reviewed submissions)
- **Columns used:** `paper_id`, `title`, `abstract`, `venue`, `year`, `novelty_score`
- **Missing values:** 0 nulls in `title`, `abstract`, `novelty_score` (full dataset reports 9 missing novelty scores out of 37,899)

## Ordinal Label Mapping (Strict Order Preserved)
The original Expert-Consensus Novelty Alignment (ECNA) score in `{-1, 0, 1, 2}` is mapped strictly monotonically to `{0, 1, 2, 3}` for multi-class supervised classification (Random Forest & XGBoost):

| Mapped Class | Original ECNA Score | Meaning | Full Dataset Count |
|---:|---:|---|---:|
| `0` | `-1` | Low / Derivative Novelty | 2,924 |
| `1` | `0` | Incremental / Limited Novelty | 7,606 |
| `2` | `1` | Moderate / Solid Novelty | 24,177 |
| `3` | `2` | High / Breakthrough Novelty | 3,183 |

## Why Other Candidate Datasets Were Not Merged
- **`allenai/novelty-judge-bench`** (`odc-by`, 299 rows in `human-only_pointwise.parquet`) uses **binary** labels (`POSITIVE`/`NEGATIVE`) rather than the 4-level ordinal ECNA scale. Merging incompatible label definitions would distort novelty semantics and introduce label noise. Therefore, it was inspected and intentionally kept separate.

## Leakage Prevention & Split Strategy
1. Duplicate removal using normalized paper titles (`normalize_title`).
2. Strict stratified **70% train / 15% validation / 15% independent test** split with fixed random seed (`42`).
3. Self-match exclusion when retrieving nearest neighbors from the 10,000-paper OpenAlex corpus.
4. Class imbalance handled **only** during training (`class_weight="balanced_subsample"` for Random Forest, `compute_sample_weight("balanced")` for XGBoost); the held-out test set remains untouched.
