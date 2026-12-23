"""Stage 4B: Supervised ML Novelty Predictor (Random Forest / XGBoost inference)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.core.config import settings
from app.schemas.pipeline import (
    ComponentSimilarity,
    NoveltyAnalysisResult,
    NoveltyFeatures,
    NoveltyPrediction,
    ResearchGap,
)
from app.services.feature_extractor import features_to_vector

logger = logging.getLogger(__name__)

_LOADED_BUNDLE: dict[str, Any] | None = None


def get_model_paths() -> tuple[Path, Path]:
    d = Path(settings.TRAINED_MODELS_DIR)
    return d / "best_novelty_model.joblib", d / "model_metadata.json"


def load_trained_model(force_reload: bool = False) -> dict[str, Any] | None:
    global _LOADED_BUNDLE
    if _LOADED_BUNDLE is not None and not force_reload:
        return _LOADED_BUNDLE
    model_path, meta_path = get_model_paths()
    if not model_path.exists() or not meta_path.exists():
        return None
    try:
        model = joblib.load(str(model_path))
        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        _LOADED_BUNDLE = {"model": model, "metadata": metadata}
        return _LOADED_BUNDLE
    except Exception as exc:
        logger.error("Failed to load trained novelty model: %s", exc)
        return None


def get_model_status() -> dict[str, Any]:
    bundle = load_trained_model()
    if not bundle:
        return {
            "loaded": False,
            "note": "No trained novelty model found. Run backend/scripts/train_novelty_models.py first.",
        }
    meta = bundle["metadata"]
    return {
        "loaded": True,
        "model_name": meta.get("best_model_name"),
        "version": meta.get("version"),
        "dataset_source": meta.get("dataset_source"),
        "class_labels": meta.get("class_labels"),
        "test_macro_f1": meta.get("test_metrics", {}).get("macro_f1"),
        "test_accuracy": meta.get("test_metrics", {}).get("accuracy"),
    }


def identify_research_gaps(
    component_similarities: list[ComponentSimilarity],
    features: NoveltyFeatures,
) -> list[ResearchGap]:
    """Identify component-level research gaps grounded in measured similarities."""
    gaps: list[ResearchGap] = []
    for cs in sorted(component_similarities, key=lambda x: x.max_similarity):
        if cs.max_similarity < 0.45:
            severity = "high"
            desc = (
                f"Strong differentiation in {cs.label} ({cs.component}): "
                f"closest retrieved paper exhibits low similarity ({cs.max_similarity:.2f})."
            )
        elif cs.max_similarity < 0.65:
            severity = "moderate"
            desc = (
                f"Partial coverage in {cs.label} ({cs.component}): "
                f"existing literature overlaps moderately (max sim {cs.max_similarity:.2f}, mean {cs.mean_similarity:.2f})."
            )
        else:
            severity = "low"
            desc = (
                f"Heavily studied {cs.label} ({cs.component}): "
                f"close prior work exists (max sim {cs.max_similarity:.2f}); differentiation requires sharper scope or stronger empirical gains."
            )
        evidence = (
            f"Closest match: '{cs.closest_paper_title[:90]}'"
            if cs.closest_paper_title
            else "No matched paper in current pool."
        )
        gaps.append(
            ResearchGap(
                component=f"{cs.label} ({cs.component})",
                severity=severity,
                description=desc,
                evidence=evidence,
            )
        )

    if features.citation_density < 15.0:
        gaps.append(
            ResearchGap(
                component="Citation Landscape",
                severity="moderate",
                description=(
                    "Retrieved neighborhood has relatively low average citation density "
                    f"({features.citation_density:.1f} citations/paper), suggesting an emerging or under-explored sub-area."
                ),
                evidence=f"Mean publication year of neighbors: {features.avg_year:.1f} (spread {features.year_spread:.0f} yrs).",
            )
        )
    return gaps


def predict_novelty(
    features: NoveltyFeatures,
    component_similarities: list[ComponentSimilarity],
) -> NoveltyAnalysisResult:
    """Run supervised ML novelty prediction and assemble research gap analysis."""
    gaps = identify_research_gaps(component_similarities, features)
    bundle = load_trained_model()

    if not bundle:
        raise RuntimeError(
            "Trained novelty ML model is not available. "
            "Execute `python backend/scripts/prepare_novelty_dataset.py` and "
            "`python backend/scripts/train_novelty_models.py` first."
        )

    model = bundle["model"]
    meta = bundle["metadata"]
    class_labels: dict[str, str] = {
        str(k): str(v) for k, v in (meta.get("class_labels") or {}).items()
    }
    x_vec = features_to_vector(features)

    pred_class = int(model.predict(x_vec)[0])
    if hasattr(model, "predict_proba"):
        raw_probs = model.predict_proba(x_vec)[0]
        classes = list(getattr(model, "classes_", range(len(raw_probs))))
        prob_map = {
            class_labels.get(str(int(c)), str(c)): round(float(p), 4)
            for c, p in zip(classes, raw_probs)
        }
        # Calibrate ordinal novelty score [0, 100] as expected normalized class index
        max_cls = max(int(c) for c in classes) if classes else 1
        expected_cls = sum(float(int(c)) * float(p) for c, p in zip(classes, raw_probs))
        novelty_score = round((expected_cls / max_cls) * 100.0, 2) if max_cls > 0 else 50.0
    else:
        prob_map = {class_labels.get(str(pred_class), str(pred_class)): 1.0}
        max_cls = max((int(k) for k in class_labels.keys()), default=1)
        novelty_score = round((pred_class / max_cls) * 100.0, 2) if max_cls > 0 else 50.0

    predicted_label = class_labels.get(str(pred_class), f"Class {pred_class}")

    prediction = NoveltyPrediction(
        predicted_class=pred_class,
        predicted_label=predicted_label,
        novelty_score=novelty_score,
        probabilities=prob_map,
        model_name=str(meta.get("best_model_name", "Unknown")),
        model_version=str(meta.get("version", "1.0")),
        dataset_source=str(meta.get("dataset_source", "Unknown")),
        is_trained_ml=True,
    )

    return NoveltyAnalysisResult(
        component_similarities=component_similarities,
        features=features,
        prediction=prediction,
        research_gaps=gaps,
    )
