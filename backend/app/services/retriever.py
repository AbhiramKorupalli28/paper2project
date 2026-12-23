"""Stage 2B: Hybrid Literature Retrieval (S_hybrid = alpha * S_sem + (1 - alpha) * S_cit)."""
from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np

from app.core.database import get_corpus_count, get_papers_by_ids
from app.schemas.pipeline import DecompositionResult, PaperRecord, RetrievalResult
from app.services.embeddings import encode_texts, search_similar_papers
from app.services.scholarly_clients import (
    search_arxiv,
    search_openalex,
    search_semantic_scholar,
)
from app.utils.text_utils import normalize_title

logger = logging.getLogger(__name__)


def _compute_recency_score(year: int | None, current_year: int = 2026) -> float:
    if not year:
        return 0.35
    age = max(0, current_year - int(year))
    # Smooth exponential decay (~0.5 at 8 years old)
    return float(max(0.05, min(1.0, math.exp(-0.085 * age))))


def compute_hybrid_scores(
    candidates: list[dict[str, Any]],
    sem_scores: dict[str, float],
    alpha: float = 0.65,
) -> list[PaperRecord]:
    """Compute normalized S_sem, S_cit (log-citations + recency), and S_hybrid."""
    if not candidates:
        return []

    raw_sems = [max(0.0, float(sem_scores.get(p["paper_id"], 0.0))) for p in candidates]
    sem_min, sem_max = min(raw_sems), max(raw_sems)
    sem_span = sem_max - sem_min

    log_cits = [
        math.log1p(max(0, int(p["citation_count"]))) if p.get("citation_count") is not None else 0.0
        for p in candidates
    ]
    cit_min, cit_max = min(log_cits), max(log_cits)
    cit_span = cit_max - cit_min

    records: list[PaperRecord] = []
    for p, raw_s, log_c in zip(candidates, raw_sems, log_cits):
        norm_sem = (raw_s - sem_min) / sem_span if sem_span > 1e-6 else raw_s
        # Blend absolute semantic similarity with relative candidate normalization for stability
        s_sem = float(max(0.0, min(1.0, 0.5 * raw_s + 0.5 * norm_sem)))

        norm_cit = (log_c - cit_min) / cit_span if cit_span > 1e-6 else (0.0 if log_c == 0 else 0.5)
        recency = _compute_recency_score(p.get("year"))
        if p.get("citation_count") is None:
            # Missing citation count (e.g., fresh arXiv preprint): rely mostly on recency without faking citations
            s_cit = float(max(0.0, min(1.0, 0.5 * recency)))
        else:
            s_cit = float(max(0.0, min(1.0, 0.70 * norm_cit + 0.30 * recency)))

        s_hybrid = float(alpha * s_sem + (1.0 - alpha) * s_cit)

        records.append(
            PaperRecord(
                paper_id=p["paper_id"],
                source=p.get("source", "unknown"),
                title=p["title"],
                authors=p.get("authors", []),
                year=p.get("year"),
                abstract=p.get("abstract", ""),
                doi=p.get("doi"),
                primary_topic=p.get("primary_topic", ""),
                domain=p.get("domain", ""),
                citation_count=p.get("citation_count"),
                referenced_works=p.get("referenced_works", []),
                venue=p.get("venue", ""),
                source_url=p.get("source_url", ""),
                semantic_score=round(raw_s, 4),
                citation_score=round(s_cit, 4),
                recency_score=round(recency, 4),
                hybrid_score=round(s_hybrid, 4),
                final_score=round(s_hybrid, 4),
                origin="initial_retrieval",
            )
        )

    records.sort(key=lambda r: r.hybrid_score, reverse=True)
    return records


def retrieve_literature(
    query_text: str,
    query_vec: np.ndarray,
    decomposition: DecompositionResult,
    alpha: float = 0.65,
    initial_top_k: int = 30,
    final_top_k: int = 10,
    enable_live_apis: bool = True,
    domain_filter: str | None = None,
) -> RetrievalResult:
    """Retrieve and hybrid-rank scholarly literature from local corpus + optional live APIs."""
    corpus_size = get_corpus_count()
    hits = search_similar_papers(
        query_vec, top_k=initial_top_k, domain_filter=domain_filter
    )
    sem_scores: dict[str, float] = {pid: score for pid, score in hits}
    paper_map = get_papers_by_ids([pid for pid, _ in hits])
    candidates: list[dict[str, Any]] = [
        paper_map[pid] for pid, _ in hits if pid in paper_map
    ]

    seen_dois = {p["doi"] for p in candidates if p.get("doi")}
    seen_titles = {normalize_title(p["title"]) for p in candidates if p.get("title")}

    live_added = 0
    live_used = False

    # Query live scholarly APIs if requested and pool is small or user wants fresh papers
    should_query_live = enable_live_apis and (len(candidates) < initial_top_k or corpus_size < 1000)
    if should_query_live:
        live_used = True
        search_q = " ".join(decomposition.keywords[:6]) if decomposition.keywords else query_text[:120]
        live_papers: list[dict[str, Any]] = []
        try:
            live_papers.extend(search_openalex(search_q, per_page=15))
        except Exception as exc:
            logger.debug("Live OpenAlex search skipped: %s", exc)
        try:
            live_papers.extend(search_arxiv(search_q, max_results=10))
        except Exception as exc:
            logger.debug("Live arXiv search skipped: %s", exc)
        try:
            live_papers.extend(search_semantic_scholar(search_q, limit=10))
        except Exception as exc:
            logger.debug("Live Semantic Scholar search skipped: %s", exc)

        new_live: list[dict[str, Any]] = []
        for lp in live_papers:
            doi = lp.get("doi")
            tnorm = normalize_title(lp.get("title", ""))
            if (doi and doi in seen_dois) or (tnorm and tnorm in seen_titles):
                continue
            if doi:
                seen_dois.add(doi)
            if tnorm:
                seen_titles.add(tnorm)
            new_live.append(lp)

        if new_live:
            live_texts = [f"{p['title']}. {p.get('abstract', '')}" for p in new_live]
            live_vecs = encode_texts(live_texts, batch_size=32)
            q_norm = query_vec / (np.linalg.norm(query_vec) + 1e-12)
            sims = live_vecs @ q_norm
            for lp, sim in zip(new_live, sims):
                sem_scores[lp["paper_id"]] = float(max(0.0, min(1.0, sim)))
                candidates.append(lp)
                live_added += 1

    ranked = compute_hybrid_scores(candidates, sem_scores, alpha=alpha)
    return RetrievalResult(
        alpha=alpha,
        initial_top_k=initial_top_k,
        final_top_k=final_top_k,
        corpus_size_searched=corpus_size,
        live_api_used=live_used,
        live_api_added=live_added,
        initial_candidates=ranked[:initial_top_k],
        top_papers=ranked[:final_top_k],
    )
