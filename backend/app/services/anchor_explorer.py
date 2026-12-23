"""Stage 3: Anchor-Paper Exploration (1-hop citation & reference expansion + co-citation)."""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any

import numpy as np

from app.core.database import get_papers_by_ids
from app.schemas.pipeline import AnchorExplorationResult, CitationEdge, PaperRecord
from app.services.embeddings import encode_texts
from app.services.retriever import _compute_recency_score
from app.services.scholarly_clients import (
    fetch_openalex_citing_works,
    fetch_openalex_works_by_ids,
)
from app.utils.text_utils import normalize_title

logger = logging.getLogger(__name__)


def _extract_oa_id(paper: PaperRecord) -> str | None:
    if paper.paper_id.startswith("oa:"):
        return paper.paper_id[3:]
    return None


def _compute_cocitation_scores(papers: list[PaperRecord]) -> tuple[dict[str, float], list[CitationEdge], int]:
    """Compute real bibliographic coupling / co-citation overlap strictly from referenced_works."""
    ref_sets: dict[str, set[str]] = {}
    for p in papers:
        if p.referenced_works:
            ref_sets[p.paper_id] = set(p.referenced_works)

    if len(ref_sets) < 2:
        return {}, [], 0

    edges: list[CitationEdge] = []
    scores: dict[str, float] = {p.paper_id: 0.0 for p in papers}
    ids = list(ref_sets.keys())
    pair_count = 0

    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            shared = ref_sets[a] & ref_sets[b]
            if shared:
                union = ref_sets[a] | ref_sets[b]
                jaccard = len(shared) / len(union) if union else 0.0
                pair_count += 1
                edges.append(
                    CitationEdge(
                        source_id=a,
                        target_id=b,
                        relation="co_citation",
                        weight=round(jaccard, 4),
                    )
                )
                scores[a] = max(scores[a], jaccard)
                scores[b] = max(scores[b], jaccard)

    # Also boost works cited frequently inside our candidate pool
    freq: Counter[str] = Counter()
    for refs in ref_sets.values():
        for r in refs:
            freq[r] += 1
    if freq:
        max_f = max(freq.values())
        if max_f > 1:
            for p in papers:
                oa_id = _extract_oa_id(p)
                if oa_id and freq[oa_id] > 1:
                    scores[p.paper_id] = max(scores[p.paper_id], freq[oa_id] / max_f)

    return scores, edges, pair_count


def explore_anchor_papers(
    initial_ranked: list[PaperRecord],
    query_vec: np.ndarray,
    anchor_count: int = 3,
    final_top_k: int = 10,
    alpha: float = 0.65,
    enable_live_apis: bool = True,
) -> AnchorExplorationResult:
    """Perform 1-hop reference/citation expansion around top anchor papers and re-rank."""
    if not initial_ranked:
        return AnchorExplorationResult(
            limitations=["No initial retrieved papers were available for anchor-paper expansion."]
        )

    anchors: list[PaperRecord] = []
    for p in initial_ranked[:anchor_count]:
        ap = p.model_copy(deep=True)
        ap.is_anchor = True
        ap.origin = "anchor"
        anchors.append(ap)

    anchor_ids = {a.paper_id for a in anchors}
    seen_ids = {p.paper_id for p in initial_ranked}
    seen_dois = {p.doi for p in initial_ranked if p.doi}
    seen_titles = {normalize_title(p.title) for p in initial_ranked if p.title}

    edges: list[CitationEdge] = []
    discovered_raw: list[tuple[dict[str, Any], str, str]] = []  # (paper_dict, origin, relation_label)
    limitations: list[str] = []

    # 1. Reference expansion (backward 1-hop)
    ref_to_anchor: dict[str, str] = {}
    local_lookup_ids: list[str] = []
    remote_ref_ids: list[str] = []

    for a in anchors:
        for ref_oa in (a.referenced_works or [])[:12]:
            pid = f"oa:{ref_oa}"
            if pid not in ref_to_anchor:
                ref_to_anchor[pid] = a.paper_id
            if pid not in seen_ids:
                local_lookup_ids.append(pid)
                remote_ref_ids.append(ref_oa)

    if local_lookup_ids:
        local_refs = get_papers_by_ids(local_lookup_ids)
        found_remote: set[str] = set()
        for pid, pdict in local_refs.items():
            found_remote.add(pid.replace("oa:", ""))
            discovered_raw.append((pdict, "reference_expansion", f"referenced_by:{ref_to_anchor.get(pid, '')}"))
        missing_remote = [rid for rid in dict.fromkeys(remote_ref_ids) if rid not in found_remote]
    else:
        missing_remote = []

    if enable_live_apis and missing_remote:
        try:
            fetched_refs = fetch_openalex_works_by_ids(missing_remote[:20], max_items=20)
            for pdict in fetched_refs:
                pid = pdict["paper_id"]
                discovered_raw.append(
                    (pdict, "reference_expansion", f"referenced_by:{ref_to_anchor.get(pid, '')}")
                )
        except Exception as exc:
            logger.debug("Reference expansion OpenAlex fetch failed: %s", exc)
            limitations.append("Live OpenAlex reference expansion failed; only local corpus links were used.")

    # 2. Citation expansion (forward 1-hop via OpenAlex cites filter)
    if enable_live_apis:
        oa_anchors = [a for a in anchors if _extract_oa_id(a)]
        if not oa_anchors:
            limitations.append(
                "Selected anchor papers do not contain OpenAlex IDs, so forward 1-hop citation expansion was unavailable."
            )
        for a in oa_anchors[:2]:
            oa_id = _extract_oa_id(a)
            if not oa_id:
                continue
            try:
                citing = fetch_openalex_citing_works(oa_id, limit=8)
                for pdict in citing:
                    discovered_raw.append((pdict, "citation_expansion", f"cites:{a.paper_id}"))
            except Exception as exc:
                logger.debug("Forward citation expansion failed for %s: %s", oa_id, exc)

    # Deduplicate discovered papers
    unique_discovered: list[tuple[dict[str, Any], str, str]] = []
    for pdict, origin, relation in discovered_raw:
        pid = pdict["paper_id"]
        doi = pdict.get("doi")
        tnorm = normalize_title(pdict.get("title", ""))
        if pid in seen_ids or (doi and doi in seen_dois) or (tnorm and tnorm in seen_titles):
            continue
        seen_ids.add(pid)
        if doi:
            seen_dois.add(doi)
        if tnorm:
            seen_titles.add(tnorm)
        unique_discovered.append((pdict, origin, relation))
        if ":" in relation:
            rel_type, target_id = relation.split(":", 1)
            edges.append(
                CitationEdge(
                    source_id=pid if rel_type == "cites" else target_id,
                    target_id=target_id if rel_type == "cites" else pid,
                    relation="cites",
                    weight=1.0,
                )
            )

    # Embed newly discovered papers to compute real semantic similarity
    discovered_records: list[PaperRecord] = []
    if unique_discovered:
        texts = [f"{p['title']}. {p.get('abstract', '')}" for p, _, _ in unique_discovered]
        vecs = encode_texts(texts, batch_size=32)
        q_norm = query_vec / (np.linalg.norm(query_vec) + 1e-12)
        sims = vecs @ q_norm

        for (pdict, origin, relation), sim in zip(unique_discovered, sims):
            raw_s = float(max(0.0, min(1.0, sim)))
            recency = _compute_recency_score(pdict.get("year"))
            cit = pdict.get("citation_count")
            s_cit = (
                float(min(1.0, 0.7 * (np.log1p(max(0, int(cit))) / 10.0) + 0.3 * recency))
                if cit is not None
                else float(0.5 * recency)
            )
            s_hybrid = float(alpha * raw_s + (1.0 - alpha) * s_cit)
            discovered_records.append(
                PaperRecord(
                    paper_id=pdict["paper_id"],
                    source=pdict.get("source", "openalex"),
                    title=pdict["title"],
                    authors=pdict.get("authors", []),
                    year=pdict.get("year"),
                    abstract=pdict.get("abstract", ""),
                    doi=pdict.get("doi"),
                    primary_topic=pdict.get("primary_topic", ""),
                    domain=pdict.get("domain", ""),
                    citation_count=cit,
                    referenced_works=pdict.get("referenced_works", []),
                    venue=pdict.get("venue", ""),
                    source_url=pdict.get("source_url", ""),
                    semantic_score=round(raw_s, 4),
                    citation_score=round(s_cit, 4),
                    recency_score=round(recency, 4),
                    hybrid_score=round(s_hybrid, 4),
                    final_score=round(s_hybrid, 4),
                    origin=origin,
                    is_anchor=False,
                    anchor_relation=relation,
                )
            )

    # Build combined pool & compute authentic co-citation / bibliographic coupling
    pool: list[PaperRecord] = []
    for p in initial_ranked:
        cp = p.model_copy(deep=True)
        if cp.paper_id in anchor_ids:
            cp.is_anchor = True
            cp.origin = "anchor"
        pool.append(cp)
    pool.extend(discovered_records)

    cocit_scores, cocit_edges, pair_count = _compute_cocitation_scores(pool)
    edges.extend(cocit_edges)
    cocit_available = pair_count > 0
    if not cocit_available:
        limitations.append(
            "No shared reference overlaps were detected among the retrieved candidate pool; co-citation scores remain 0.0."
        )

    for p in pool:
        cc = float(cocit_scores.get(p.paper_id, 0.0))
        p.cocitation_score = round(cc, 4)
        if cocit_available:
            # Blend hybrid score with co-citation relevance (85% hybrid + 15% co-citation)
            p.final_score = round(0.85 * p.hybrid_score + 0.15 * cc, 4)
        else:
            p.final_score = round(p.hybrid_score, 4)

    pool.sort(key=lambda r: r.final_score, reverse=True)
    discovered_records.sort(key=lambda r: r.final_score, reverse=True)

    return AnchorExplorationResult(
        anchor_papers=anchors,
        discovered_papers=discovered_records[:15],
        final_ranked_papers=pool[:final_top_k],
        edges=edges[:60],
        cocitation_available=cocit_available,
        cocitation_pairs_count=pair_count,
        limitations=limitations,
    )
