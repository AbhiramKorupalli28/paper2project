"""Stage 4A: Component-Level Novelty Feature Extraction (identical for training & inference)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.schemas.pipeline import ComponentSimilarity, NoveltyFeatures, PaperRecord
from app.services.embeddings import get_paper_vectors

FEATURE_NAMES: list[str] = [
    "p_max_sim",
    "p_mean_sim",
    "o_max_sim",
    "o_mean_sim",
    "m_max_sim",
    "m_mean_sim",
    "t_max_sim",
    "t_mean_sim",
    "f_max_sim",
    "f_mean_sim",
    "overall_max_sim",
    "overall_mean_sim",
    "citation_density",
    "log_citation_density",
    "avg_year",
    "year_spread",
    "corpus_neighbor_count",
]

COMPONENT_LABELS = {
    "P": "Problem Statement",
    "O": "Objectives",
    "M": "Methodology",
    "T": "Technical Concepts",
    "F": "Implementation Features",
}


def compute_features_from_vectors(
    component_vecs: dict[str, np.ndarray],
    neighbor_vecs: np.ndarray,
    citation_counts: list[int | None],
    years: list[int | None],
) -> dict[str, float]:
    """Compute exact feature dict from pre-normalized component & neighbor vectors."""
    feats: dict[str, float] = {}
    n_neighbors = int(neighbor_vecs.shape[0]) if neighbor_vecs.ndim == 2 else 0

    for comp_key in ("P", "O", "M", "T", "F"):
        prefix = comp_key.lower()
        q = component_vecs.get(comp_key)
        if q is None or n_neighbors == 0:
            feats[f"{prefix}_max_sim"] = 0.0
            feats[f"{prefix}_mean_sim"] = 0.0
            continue
        q_arr = np.asarray(q, dtype=np.float32).reshape(-1)
        q_norm = np.linalg.norm(q_arr)
        if q_norm > 0:
            q_arr = q_arr / q_norm
        sims = neighbor_vecs @ q_arr
        sims = np.clip(sims, 0.0, 1.0)
        feats[f"{prefix}_max_sim"] = float(np.max(sims))
        feats[f"{prefix}_mean_sim"] = float(np.mean(sims))

    g_vec = component_vecs.get("g")
    if g_vec is not None and n_neighbors > 0:
        g_arr = np.asarray(g_vec, dtype=np.float32).reshape(-1)
        g_norm = np.linalg.norm(g_arr)
        if g_norm > 0:
            g_arr = g_arr / g_norm
        g_sims = np.clip(neighbor_vecs @ g_arr, 0.0, 1.0)
        feats["overall_max_sim"] = float(np.max(g_sims))
        feats["overall_mean_sim"] = float(np.mean(g_sims))
    else:
        feats["overall_max_sim"] = float(
            np.mean([feats[f"{c}_max_sim"] for c in ("p", "o", "m", "t", "f")])
        )
        feats["overall_mean_sim"] = float(
            np.mean([feats[f"{c}_mean_sim"] for c in ("p", "o", "m", "t", "f")])
        )

    valid_cits = [max(0, int(c)) for c in citation_counts if c is not None]
    cit_density = float(np.mean(valid_cits)) if valid_cits else 0.0
    feats["citation_density"] = cit_density
    feats["log_citation_density"] = float(math.log1p(cit_density))

    valid_years = [int(y) for y in years if y is not None and 1950 <= int(y) <= 2027]
    if valid_years:
        feats["avg_year"] = float(np.mean(valid_years))
        feats["year_spread"] = float(max(valid_years) - min(valid_years))
    else:
        feats["avg_year"] = 2022.0
        feats["year_spread"] = 0.0

    feats["corpus_neighbor_count"] = float(n_neighbors)
    return feats


def extract_novelty_features(
    component_vecs: dict[str, np.ndarray],
    papers: list[PaperRecord],
) -> tuple[NoveltyFeatures, list[ComponentSimilarity]]:
    """Compute NoveltyFeatures and per-component breakdown against retrieved papers."""
    if not papers:
        empty_feats = NoveltyFeatures(
            p_max_sim=0.0, p_mean_sim=0.0, o_max_sim=0.0, o_mean_sim=0.0,
            m_max_sim=0.0, m_mean_sim=0.0, t_max_sim=0.0, t_mean_sim=0.0,
            f_max_sim=0.0, f_mean_sim=0.0, overall_max_sim=0.0, overall_mean_sim=0.0,
            citation_density=0.0, log_citation_density=0.0,
            avg_year=2022.0, year_spread=0.0, corpus_neighbor_count=0,
        )
        return empty_feats, [
            ComponentSimilarity(
                component=c,
                label=COMPONENT_LABELS[c],
                max_similarity=0.0,
                mean_similarity=0.0,
                novelty_signal=1.0,
            )
            for c in ("P", "O", "M", "T", "F")
        ]

    pids = [p.paper_id for p in papers]
    fallback_texts = {p.paper_id: f"{p.title}. {p.abstract}" for p in papers}
    vec_map = get_paper_vectors(pids, fallback_texts=fallback_texts)

    ordered_papers = [p for p in papers if p.paper_id in vec_map]
    if not ordered_papers:
        return extract_novelty_features(component_vecs, [])

    mat = np.vstack([vec_map[p.paper_id] for p in ordered_papers]).astype(np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    mat = np.divide(mat, norms, out=np.zeros_like(mat), where=norms > 0)

    feat_dict = compute_features_from_vectors(
        component_vecs=component_vecs,
        neighbor_vecs=mat,
        citation_counts=[p.citation_count for p in ordered_papers],
        years=[p.year for p in ordered_papers],
    )

    comp_sims: list[ComponentSimilarity] = []
    for c in ("P", "O", "M", "T", "F"):
        q = np.asarray(component_vecs[c], dtype=np.float32).reshape(-1)
        q = q / (np.linalg.norm(q) + 1e-12)
        sims = np.clip(mat @ q, 0.0, 1.0)
        best_idx = int(np.argmax(sims))
        max_s = float(sims[best_idx])
        mean_s = float(np.mean(sims))
        comp_sims.append(
            ComponentSimilarity(
                component=c,
                label=COMPONENT_LABELS[c],
                max_similarity=round(max_s, 4),
                mean_similarity=round(mean_s, 4),
                novelty_signal=round(1.0 - max_s, 4),
                closest_paper_title=ordered_papers[best_idx].title,
                closest_paper_id=ordered_papers[best_idx].paper_id,
            )
        )

    features = NoveltyFeatures(
        **{
            k: (int(v) if k == "corpus_neighbor_count" else round(float(v), 4))
            for k, v in feat_dict.items()
        }
    )
    return features, comp_sims


def features_to_vector(features: NoveltyFeatures | dict[str, Any]) -> np.ndarray:
    d = features.model_dump() if isinstance(features, NoveltyFeatures) else features
    return np.array([[float(d.get(name, 0.0)) for name in FEATURE_NAMES]], dtype=np.float32)
