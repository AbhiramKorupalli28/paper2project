"""Evaluate Retrieval Methods 1, 2, and 3 across 15 diverse multi-domain research queries.

Compares:
  Method 1: Semantic-only (alpha=1.0, S_sem)
  Method 2: Semantic + Bibliographic (alpha=0.65, S_hybrid = 0.65*S_sem + 0.35*S_cit)
  Method 3: Semantic + Bibliographic + Co-citation (0.85*S_hybrid + 0.15*S_cocit)

Uses identical queries and identical pooled relevance judgments across all 3 methods.
Reports Precision@10, Recall@10, nDCG@10, and MRR (per-query, per-domain, and overall average).
Saves CSV & JSON outputs to backend/experiments/ and research/experimental_results/.
"""
from __future__ import annotations

import csv
import json
import logging
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import get_papers_by_ids
from app.services.anchor_explorer import _compute_cocitation_scores
from app.services.embeddings import encode_texts, load_npy_index
from app.services.retriever import compute_hybrid_scores

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("evaluate_retrieval")

EVAL_QUERIES: list[dict[str, Any]] = [
    # Physical Sciences (4)
    {
        "id": "Q01",
        "domain": "Physical Sciences",
        "query": "graph neural networks and transformers for molecular property prediction and drug discovery",
        "required_terms": ["neural", "graph", "transformer", "molecular", "deep learning", "prediction"],
    },
    {
        "id": "Q02",
        "domain": "Physical Sciences",
        "query": "quantum error correction codes for fault tolerant superconducting qubits",
        "required_terms": ["quantum", "error correction", "qubit", "fault", "code", "superconducting"],
    },
    {
        "id": "Q03",
        "domain": "Physical Sciences",
        "query": "solid state lithium battery electrolyte materials for high energy density renewable storage",
        "required_terms": ["battery", "lithium", "electrolyte", "solid", "energy", "material", "storage"],
    },
    {
        "id": "Q04",
        "domain": "Physical Sciences",
        "query": "autonomous mobile robot path planning using visual SLAM and deep reinforcement learning",
        "required_terms": ["robot", "autonomous", "navigation", "vision", "slam", "reinforcement", "planning"],
    },
    # Health Sciences (4)
    {
        "id": "Q05",
        "domain": "Health Sciences",
        "query": "deep learning segmentation for early cancer tumor detection in radiology MRI and CT scans",
        "required_terms": ["deep learning", "medical imaging", "mri", "ct", "cancer", "tumor", "diagnosis", "segmentation"],
    },
    {
        "id": "Q06",
        "domain": "Health Sciences",
        "query": "immune checkpoint inhibitor resistance biomarkers in cancer immunotherapy clinical trials",
        "required_terms": ["immunotherapy", "cancer", "checkpoint", "biomarker", "clinical", "treatment", "response"],
    },
    {
        "id": "Q07",
        "domain": "Health Sciences",
        "query": "cardiovascular disease risk prediction using longitudinal electronic health records and epidemiology",
        "required_terms": ["cardiovascular", "risk", "epidemiology", "disease", "patient", "prediction", "mortality"],
    },
    {
        "id": "Q08",
        "domain": "Health Sciences",
        "query": "telemedicine digital interventions for adolescent anxiety and depression mental health care",
        "required_terms": ["telemedicine", "mental health", "depression", "anxiety", "digital", "intervention", "public health"],
    },
    # Life Sciences (4)
    {
        "id": "Q09",
        "domain": "Life Sciences",
        "query": "deep learning protein folding structure prediction and enzyme function annotation",
        "required_terms": ["protein", "structure", "prediction", "folding", "bioinformatics", "sequence", "enzyme"],
    },
    {
        "id": "Q10",
        "domain": "Life Sciences",
        "query": "CRISPR Cas9 gene editing off-target detection and therapeutic genome engineering",
        "required_terms": ["crispr", "gene editing", "genome", "cas9", "target", "rna", "therapy"],
    },
    {
        "id": "Q11",
        "domain": "Life Sciences",
        "query": "impact of climate warming on forest biodiversity conservation and species distribution",
        "required_terms": ["climate", "biodiversity", "species", "ecology", "conservation", "ecosystem", "warming"],
    },
    {
        "id": "Q12",
        "domain": "Life Sciences",
        "query": "soil microbiome engineering for drought tolerant sustainable agriculture and crop yield",
        "required_terms": ["microbiome", "soil", "agriculture", "crop", "yield", "drought", "sustainable", "plant"],
    },
    # Social Sciences (3)
    {
        "id": "Q13",
        "domain": "Social Sciences",
        "query": "generative artificial intelligence tutoring systems and student academic learning outcomes",
        "required_terms": ["artificial intelligence", "education", "student", "learning", "teaching", "academic", "outcomes"],
    },
    {
        "id": "Q14",
        "domain": "Social Sciences",
        "query": "automation impact on wage inequality employment and labor market policy interventions",
        "required_terms": ["inequality", "labor", "market", "wage", "employment", "policy", "economic", "automation"],
    },
    {
        "id": "Q15",
        "domain": "Social Sciences",
        "query": "social media misinformation spread cognitive bias and fact checking behavior",
        "required_terms": ["misinformation", "social media", "fact", "behavior", "psychology", "cognitive", "news"],
    },
]


def grade_relevance(paper: dict[str, Any], domain: str, required_terms: list[str]) -> int:
    """Transparent pooled relevance grading (0, 1, 2) strictly from metadata + abstract."""
    text = f"{paper.get('title', '')} {paper.get('primary_topic', '')} {paper.get('abstract', '')}".lower()
    hits = sum(1 for t in required_terms if t.lower() in text)
    domain_match = paper.get("domain") == domain
    if hits >= 4 and domain_match:
        return 2
    if hits >= 3 or (hits >= 2 and domain_match):
        return 1
    return 0


def compute_metrics(ranked_ids: list[str], rel_map: dict[str, int], k: int = 10) -> dict[str, float]:
    top_k = ranked_ids[:k]
    total_rel = sum(1 for v in rel_map.values() if v > 0)
    rels = [rel_map.get(pid, 0) for pid in top_k]
    binary_hits = sum(1 for r in rels if r > 0)

    precision_at_k = binary_hits / k
    recall_at_k = (binary_hits / total_rel) if total_rel > 0 else 0.0

    dcg = sum((2**r - 1) / math.log2(i + 2) for i, r in enumerate(rels))
    ideal_rels = sorted(rel_map.values(), reverse=True)[:k]
    idcg = sum((2**r - 1) / math.log2(i + 2) for i, r in enumerate(ideal_rels))
    ndcg_at_k = (dcg / idcg) if idcg > 0 else 0.0

    mrr = 0.0
    for i, r in enumerate(rels):
        if r > 0:
            mrr = 1.0 / (i + 1)
            break

    return {
        "precision@10": round(precision_at_k, 4),
        "recall@10": round(recall_at_k, 4),
        "ndcg@10": round(ndcg_at_k, 4),
        "mrr": round(mrr, 4),
    }


def main() -> None:
    idx = load_npy_index(force_reload=True)
    if idx is None:
        logger.error("Corpus embedding index not found. Run build_embeddings.py first.")
        sys.exit(1)

    vecs = idx["vectors"]
    all_pids = idx["paper_ids"]
    query_texts = [q["query"] for q in EVAL_QUERIES]
    q_vecs = encode_texts(query_texts, batch_size=16)

    per_query_rows: list[dict[str, Any]] = []
    judgments_doc: dict[str, Any] = {
        "note": (
            "Pooled graded relevance judgments (0=not relevant, 1=partially relevant, 2=highly relevant) "
            "generated via transparent, reproducible multi-term + domain criteria across the top-50 candidate pool. "
            "Human expert re-annotation is recommended for camera-ready publication."
        ),
        "queries": {},
    }

    method_agg: dict[str, list[dict[str, float]]] = defaultdict(list)
    domain_agg: dict[tuple[str, str], list[dict[str, float]]] = defaultdict(list)

    pool_k = 50
    for q_obj, q_vec in zip(EVAL_QUERIES, q_vecs):
        sims = vecs @ q_vec
        top_idx = np.argpartition(sims, -pool_k)[-pool_k:]
        top_idx = top_idx[np.argsort(-sims[top_idx])]

        pool_ids = [all_pids[i] for i in top_idx]
        sem_map = {all_pids[i]: float(max(0.0, min(1.0, sims[i]))) for i in top_idx}
        paper_map = get_papers_by_ids(pool_ids)
        candidates = [paper_map[pid] for pid in pool_ids if pid in paper_map]

        # Build identical relevance judgments for the pool BEFORE ranking methods
        rel_map: dict[str, int] = {
            p["paper_id"]: grade_relevance(p, q_obj["domain"], q_obj["required_terms"])
            for p in candidates
        }
        judgments_doc["queries"][q_obj["id"]] = {
            "domain": q_obj["domain"],
            "query": q_obj["query"],
            "total_relevant_in_pool": sum(1 for v in rel_map.values() if v > 0),
            "judgments": rel_map,
        }

        # Method 1: Semantic-only (alpha=1.0)
        m1_records = compute_hybrid_scores(candidates, sem_map, alpha=1.0)
        m1_ids = [r.paper_id for r in m1_records]

        # Method 2: Semantic + Bibliographic (alpha=0.65)
        m2_records = compute_hybrid_scores(candidates, sem_map, alpha=0.65)
        m2_ids = [r.paper_id for r in m2_records]

        # Method 3: Semantic + Bibliographic + Co-citation (0.85*hybrid + 0.15*cocit)
        cocit_scores, _, pair_count = _compute_cocitation_scores(m2_records)
        m3_records = [r.model_copy(deep=True) for r in m2_records]
        for r in m3_records:
            cc = float(cocit_scores.get(r.paper_id, 0.0))
            r.cocitation_score = cc
            r.final_score = (0.85 * r.hybrid_score + 0.15 * cc) if pair_count > 0 else r.hybrid_score
        m3_records.sort(key=lambda r: r.final_score, reverse=True)
        m3_ids = [r.paper_id for r in m3_records]

        for m_name, r_ids in [
            ("Method 1: Semantic-Only", m1_ids),
            ("Method 2: Semantic + Bibliographic", m2_ids),
            ("Method 3: Semantic + Bibliographic + Co-citation", m3_ids),
        ]:
            met = compute_metrics(r_ids, rel_map, k=10)
            method_agg[m_name].append(met)
            domain_agg[(m_name, q_obj["domain"])].append(met)
            per_query_rows.append(
                {
                    "query_id": q_obj["id"],
                    "domain": q_obj["domain"],
                    "method": m_name,
                    "cocitation_pairs": pair_count if "Co-citation" in m_name else 0,
                    **met,
                }
            )

    summary_table = []
    for m_name, items in method_agg.items():
        summary_table.append(
            {
                "method": m_name,
                "precision@10": round(float(np.mean([x["precision@10"] for x in items])), 4),
                "recall@10": round(float(np.mean([x["recall@10"] for x in items])), 4),
                "ndcg@10": round(float(np.mean([x["ndcg@10"] for x in items])), 4),
                "mrr": round(float(np.mean([x["mrr"] for x in items])), 4),
            }
        )

    per_domain_table = []
    for (m_name, dom), items in sorted(domain_agg.items()):
        per_domain_table.append(
            {
                "domain": dom,
                "method": m_name,
                "precision@10": round(float(np.mean([x["precision@10"] for x in items])), 4),
                "recall@10": round(float(np.mean([x["recall@10"] for x in items])), 4),
                "ndcg@10": round(float(np.mean([x["ndcg@10"] for x in items])), 4),
                "mrr": round(float(np.mean([x["mrr"] for x in items])), 4),
            }
        )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_size": len(all_pids),
        "num_queries": len(EVAL_QUERIES),
        "pool_k": pool_k,
        "alpha_hybrid": 0.65,
        "cocitation_weight": 0.15,
        "summary": summary_table,
        "per_domain": per_domain_table,
        "per_query": per_query_rows,
        "judgment_methodology": judgments_doc["note"],
    }

    # Save artifacts
    exp_dir = Path(settings.EXPERIMENTS_DIR)
    res_dir = Path(settings.RESEARCH_DIR) / "experimental_results"
    eval_dir = Path(settings.RESEARCH_DIR) / "evaluation"
    for d in (exp_dir, res_dir, eval_dir):
        d.mkdir(parents=True, exist_ok=True)

    (exp_dir / "retrieval_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (res_dir / "retrieval_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (eval_dir / "retrieval_relevance_judgments.json").write_text(json.dumps(judgments_doc, indent=2), encoding="utf-8")

    csv_path = exp_dir / "retrieval_evaluation_per_query.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(per_query_rows[0].keys()))
        writer.writeheader()
        writer.writerows(per_query_rows)
    (res_dir / "retrieval_evaluation_per_query.csv").write_text(csv_path.read_text(encoding="utf-8"), encoding="utf-8")

    sum_csv = res_dir / "retrieval_ablation_summary.csv"
    with open(sum_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_table[0].keys()))
        writer.writeheader()
        writer.writerows(summary_table)

    logger.info("=== Retrieval Evaluation Summary (15 Queries, Corpus=%d) ===", len(all_pids))
    for row in summary_table:
        logger.info(
            "  %-48s | P@10=%.4f | R@10=%.4f | nDCG@10=%.4f | MRR=%.4f",
            row["method"], row["precision@10"], row["recall@10"], row["ndcg@10"], row["mrr"],
        )


if __name__ == "__main__":
    main()
