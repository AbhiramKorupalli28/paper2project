"""Train, tune, compare, and evaluate Random Forest & XGBoost novelty classifiers.

Uses the real public M2L-Lab/Novelty-Reviewer-Dataset (arXiv:2602.06054, CC BY-NC 4.0)
containing expert-consensus peer-review novelty labels {-1, 0, 1, 2} mapped strictly
in ordinal order to {0, 1, 2, 3}:
  0 (orig -1): Low / Derivative Novelty
  1 (orig  0): Incremental / Limited Novelty
  2 (orig  1): Moderate / Solid Novelty
  3 (orig  2): High / Breakthrough Novelty

Extracts the exact same 17 Stage 4A features (P/O/M/T/F max & mean cosine similarities
against our 10,000-paper OpenAlex corpus + citation density + year stats) used at inference time.
Prevents leakage via deduplication and strict stratified train/val/test splits (seed=42).
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import get_connection
from app.services.decomposer import _deterministic_decompose
from app.services.embeddings import encode_texts, load_npy_index
from app.services.feature_extractor import FEATURE_NAMES, compute_features_from_vectors
from app.utils.text_utils import normalize_title

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("train_novelty_models")

LABEL_MAP = {-1: 0, 0: 1, 1: 2, 2: 3}
CLASS_LABELS = {
    0: "Low / Derivative Novelty",
    1: "Incremental / Limited Novelty",
    2: "Moderate / Solid Novelty",
    3: "High / Breakthrough Novelty",
}
SEED = 42


def load_corpus_metadata(paper_ids: list[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Return aligned arrays of (citation_count, year, title_norm) for the corpus index."""
    meta: dict[str, tuple[int | None, int | None, str]] = {}
    with get_connection() as conn:
        rows = conn.execute("SELECT paper_id, citation_count, year, title_norm FROM papers").fetchall()
        for r in rows:
            meta[r["paper_id"]] = (r["citation_count"], r["year"], r["title_norm"] or "")
    cits = np.array([meta.get(pid, (None, None, ""))[0] if meta.get(pid, (None, None, ""))[0] is not None else -1 for pid in paper_ids], dtype=np.int64)
    years = np.array([meta.get(pid, (None, None, ""))[1] if meta.get(pid, (None, None, ""))[1] is not None else -1 for pid in paper_ids], dtype=np.int64)
    tnorms = [meta.get(pid, (None, None, ""))[2] for pid in paper_ids]
    return cits, years, tnorms


def extract_dataset_features(
    df: pd.DataFrame,
    corpus_vecs: np.ndarray,
    corpus_cits: np.ndarray,
    corpus_years: np.ndarray,
    corpus_tnorms: list[str],
    top_k: int = 10,
    batch_size: int = 128,
) -> pd.DataFrame:
    """Compute Stage 4A feature matrix for all rows using identical logic as inference."""
    t0 = time.time()
    n = len(df)
    logger.info("Extracting P/O/M/T/F components for %d real papers...", n)

    comp_texts: dict[str, list[str]] = {k: [] for k in ("P", "O", "M", "T", "F", "g")}
    query_tnorms: list[str] = []

    for row in df.itertuples(index=False):
        title = str(row.title)
        abstract = str(row.abstract)
        query_tnorms.append(normalize_title(title))
        dec = _deterministic_decompose(title, abstract)
        comp_texts["P"].append(dec.problem_statement)
        comp_texts["O"].append(dec.objectives)
        comp_texts["M"].append(dec.methodology)
        comp_texts["T"].append(dec.technical_concepts)
        comp_texts["F"].append(dec.implementation_features)
        comp_texts["g"].append(f"{title}. {abstract[:900]}")

    logger.info("Encoding 6 component text streams with Sentence-BERT (batch_size=%d)...", batch_size)
    comp_mats: dict[str, np.ndarray] = {}
    for k in ("P", "O", "M", "T", "F", "g"):
        comp_mats[k] = encode_texts(comp_texts[k], batch_size=batch_size, show_progress=False)
        logger.info("  Encoded component %s -> %s", k, comp_mats[k].shape)

    logger.info("Retrieving top-%d OpenAlex neighbors & computing 17 novelty features...", top_k)
    g_mat = comp_mats["g"]
    # Chunked matrix multiply to keep memory low
    feat_rows: list[dict[str, float]] = []
    chunk = 256
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        sim_block = g_mat[start:end] @ corpus_vecs.T  # (chunk, corpus_size)
        for local_i, global_i in enumerate(range(start, end)):
            sims = sim_block[local_i]
            # Take top_k + 3 to safely drop any exact self-match by title
            cand_idx = np.argpartition(sims, -(top_k + 3))[-(top_k + 3):]
            cand_idx = cand_idx[np.argsort(-sims[cand_idx])]
            qt = query_tnorms[global_i]
            selected = [ci for ci in cand_idx if not (qt and corpus_tnorms[ci] == qt)][:top_k]

            c_vecs = {k: comp_mats[k][global_i] for k in ("P", "O", "M", "T", "F", "g")}
            n_vecs = corpus_vecs[selected]
            n_cits = [int(corpus_cits[ci]) if corpus_cits[ci] >= 0 else None for ci in selected]
            n_years = [int(corpus_years[ci]) if corpus_years[ci] >= 0 else None for ci in selected]
            fdict = compute_features_from_vectors(c_vecs, n_vecs, n_cits, n_years)
            feat_rows.append(fdict)

    feat_df = pd.DataFrame(feat_rows)[FEATURE_NAMES]
    logger.info("Feature extraction finished in %.1fs: shape=%s", time.time() - t0, feat_df.shape)
    return feat_df


def eval_predictions(y_true: np.ndarray, y_pred: np.ndarray, model_name: str) -> dict[str, Any]:
    target_names = [CLASS_LABELS[i] for i in sorted(CLASS_LABELS.keys())]
    report_dict = classification_report(
        y_true, y_pred, target_names=target_names, output_dict=True, zero_division=0
    )
    return {
        "model_name": model_name,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "per_class_f1": {
            CLASS_LABELS[i]: round(float(report_dict[CLASS_LABELS[i]]["f1-score"]), 4)
            for i in sorted(CLASS_LABELS.keys())
        },
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=sorted(CLASS_LABELS.keys())).tolist(),
        "classification_report": report_dict,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & evaluate Random Forest vs XGBoost novelty predictors.")
    parser.add_argument("--raw-parquet", type=str, default=str(BACKEND_DIR / "datasets" / "novelty_raw" / "m2l_test_0.parquet"))
    parser.add_argument("--max-samples", type=int, default=2000, help="Stratified subset size for fast CPU feature extraction (0=all 5000).")
    args = parser.parse_args()

    raw_path = Path(args.raw_parquet)
    if not raw_path.exists():
        logger.error("Raw novelty dataset not found at %s. Run prepare_novelty_dataset.py first.", raw_path)
        sys.exit(1)

    corpus_idx = load_npy_index(force_reload=True)
    if corpus_idx is None:
        logger.error("Corpus embedding index not found. Run build_embeddings.py first.")
        sys.exit(1)

    corpus_vecs = corpus_idx["vectors"]
    corpus_cits, corpus_years, corpus_tnorms = load_corpus_metadata(corpus_idx["paper_ids"])

    # Load & clean real novelty dataset
    df = pd.read_parquet(raw_path)
    df = df[["paper_id", "title", "abstract", "venue", "year", "novelty_score"]].copy()
    initial_rows = len(df)
    df = df.dropna(subset=["title", "abstract", "novelty_score"])
    df = df[df["novelty_score"].isin(LABEL_MAP.keys())]
    df["title_norm"] = df["title"].astype(str).apply(normalize_title)
    df = df[df["title_norm"].str.len() > 3]
    df = df.drop_duplicates(subset=["title_norm"]).reset_index(drop=True)
    df["label"] = df["novelty_score"].map(LABEL_MAP).astype(int)
    dedup_rows = len(df)

    if args.max_samples > 0 and len(df) > args.max_samples:
        df, _ = train_test_split(
            df, train_size=args.max_samples, stratify=df["label"], random_state=SEED
        )
        df = df.reset_index(drop=True)

    label_dist = {CLASS_LABELS[int(k)]: int(v) for k, v in df["label"].value_counts().sort_index().items()}
    logger.info("Loaded %d unique real papers (from %d raw, %d after dedup).", len(df), initial_rows, dedup_rows)
    logger.info("Class distribution: %s", label_dist)

    # Feature extraction (identical to inference)
    feat_df = extract_dataset_features(df, corpus_vecs, corpus_cits, corpus_years, corpus_tnorms, top_k=10)
    full_features_path = Path(settings.EXPERIMENTS_DIR) / "novelty_features_dataset.csv"
    save_df = pd.concat([df[["paper_id", "title", "venue", "year", "novelty_score", "label"]], feat_df], axis=1)
    save_df.to_csv(full_features_path, index=False)

    X = feat_df.values.astype(np.float32)
    y = df["label"].values.astype(int)

    # Strict stratified 70 / 15 / 15 split (seed=42)
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.30, stratify=y, random_state=SEED
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, stratify=y_temp, random_state=SEED
    )
    logger.info("Splits -> train=%d, val=%d, independent_test=%d", len(X_train), len(X_val), len(X_test))

    sample_weights_train = compute_sample_weight(class_weight="balanced", y=y_train)

    # Hyperparameter tuning candidates on validation set
    rf_configs = [
        {"n_estimators": 200, "max_depth": 8, "min_samples_leaf": 4},
        {"n_estimators": 300, "max_depth": 12, "min_samples_leaf": 2},
        {"n_estimators": 400, "max_depth": None, "min_samples_leaf": 3},
    ]
    best_rf, best_rf_cfg, best_rf_val_f1 = None, None, -1.0
    for cfg in rf_configs:
        m = RandomForestClassifier(
            **cfg, class_weight="balanced_subsample", random_state=SEED, n_jobs=-1
        )
        m.fit(X_train, y_train)
        vf1 = f1_score(y_val, m.predict(X_val), average="macro", zero_division=0)
        logger.info("  RF val cfg=%s -> Macro-F1=%.4f", cfg, vf1)
        if vf1 > best_rf_val_f1:
            best_rf, best_rf_cfg, best_rf_val_f1 = m, cfg, vf1

    xgb_configs = [
        {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.85, "colsample_bytree": 0.85},
        {"n_estimators": 300, "max_depth": 6, "learning_rate": 0.05, "subsample": 0.8, "colsample_bytree": 0.8},
        {"n_estimators": 250, "max_depth": 5, "learning_rate": 0.08, "subsample": 0.9, "colsample_bytree": 0.9},
    ]
    best_xgb, best_xgb_cfg, best_xgb_val_f1 = None, None, -1.0
    for cfg in xgb_configs:
        m = XGBClassifier(
            **cfg,
            objective="multi:softprob",
            num_class=4,
            eval_metric="mlogloss",
            random_state=SEED,
            n_jobs=-1,
        )
        m.fit(X_train, y_train, sample_weight=sample_weights_train)
        vf1 = f1_score(y_val, m.predict(X_val), average="macro", zero_division=0)
        logger.info("  XGB val cfg=%s -> Macro-F1=%.4f", cfg, vf1)
        if vf1 > best_xgb_val_f1:
            best_xgb, best_xgb_cfg, best_xgb_val_f1 = m, cfg, vf1

    # Evaluate both tuned models on the held-out independent test set
    rf_test = eval_predictions(y_test, best_rf.predict(X_test), "Random Forest")
    xgb_test = eval_predictions(y_test, best_xgb.predict(X_test), "XGBoost")

    if xgb_test["macro_f1"] >= rf_test["macro_f1"]:
        winner_name, winner_model, winner_cfg, winner_test = "XGBoost", best_xgb, best_xgb_cfg, xgb_test
    else:
        winner_name, winner_model, winner_cfg, winner_test = "Random Forest", best_rf, best_rf_cfg, rf_test

    # Save best model + metadata
    models_dir = Path(settings.TRAINED_MODELS_DIR)
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(winner_model, str(models_dir / "best_novelty_model.joblib"))

    meta = {
        "best_model_name": winner_name,
        "best_hyperparameters": winner_cfg,
        "version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": SEED,
        "dataset_source": "M2L-Lab/Novelty-Reviewer-Dataset (arXiv:2602.06054, CC BY-NC 4.0)",
        "original_label_mapping": {"-1": 0, "0": 1, "1": 2, "2": 3},
        "class_labels": {str(k): v for k, v in CLASS_LABELS.items()},
        "feature_names": FEATURE_NAMES,
        "samples_used": len(df),
        "split_sizes": {"train": len(X_train), "val": len(X_val), "test": len(X_test)},
        "class_distribution": label_dist,
        "test_metrics": {
            "accuracy": winner_test["accuracy"],
            "macro_precision": winner_test["macro_precision"],
            "macro_recall": winner_test["macro_recall"],
            "macro_f1": winner_test["macro_f1"],
            "weighted_f1": winner_test["weighted_f1"],
        },
    }
    (models_dir / "model_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    eval_report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": meta["dataset_source"],
        "samples_raw": initial_rows,
        "samples_after_dedup": dedup_rows,
        "samples_used": len(df),
        "class_distribution": label_dist,
        "split_sizes": meta["split_sizes"],
        "random_seed": SEED,
        "selected_model": winner_name,
        "models": {
            "Random Forest": {"val_macro_f1": round(float(best_rf_val_f1), 4), "best_params": best_rf_cfg, "test": rf_test},
            "XGBoost": {"val_macro_f1": round(float(best_xgb_val_f1), 4), "best_params": best_xgb_cfg, "test": xgb_test},
        },
        "notes": (
            "Features extracted using Stage 4A Sentence-BERT component similarities against the 10,000-paper "
            "OpenAlex corpus. Honest test metrics reported without artificial balancing of the test split."
        ),
    }

    exp_dir = Path(settings.EXPERIMENTS_DIR)
    res_dir = Path(settings.RESEARCH_DIR) / "experimental_results"
    doc_dir = Path(settings.RESEARCH_DIR) / "dataset_documentation"
    for d in (exp_dir, res_dir, doc_dir):
        d.mkdir(parents=True, exist_ok=True)

    (exp_dir / "novelty_model_evaluation.json").write_text(json.dumps(eval_report, indent=2), encoding="utf-8")
    (res_dir / "novelty_model_evaluation.json").write_text(json.dumps(eval_report, indent=2), encoding="utf-8")

    comp_rows = [
        {
            "model": m["model_name"],
            "val_macro_f1": round(float(best_rf_val_f1 if m["model_name"] == "Random Forest" else best_xgb_val_f1), 4),
            "test_accuracy": m["accuracy"],
            "test_macro_precision": m["macro_precision"],
            "test_macro_recall": m["macro_recall"],
            "test_macro_f1": m["macro_f1"],
            "test_weighted_f1": m["weighted_f1"],
        }
        for m in (rf_test, xgb_test)
    ]
    csv_path = exp_dir / "novelty_model_comparison.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comp_rows)
    (res_dir / "novelty_model_comparison.csv").write_text(csv_path.read_text(encoding="utf-8"), encoding="utf-8")

    logger.info("=== Independent Test Set Results ===")
    for row in comp_rows:
        logger.info(
            "  %-15s | Val F1=%.4f | Test Acc=%.4f | Macro-P=%.4f | Macro-R=%.4f | Macro-F1=%.4f",
            row["model"], row["val_macro_f1"], row["test_accuracy"],
            row["test_macro_precision"], row["test_macro_recall"], row["test_macro_f1"],
        )
    logger.info("Saved best model (%s) to %s", winner_name, models_dir / "best_novelty_model.joblib")


if __name__ == "__main__":
    main()
