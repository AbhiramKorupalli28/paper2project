"""Full 5-stage Paper2Project pipeline orchestrator."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.core.database import save_analysis
from app.schemas.pipeline import FullPipelineResponse, IdeaInputRequest
from app.services.anchor_explorer import explore_anchor_papers
from app.services.decomposer import decompose_idea
from app.services.embeddings import encode_components
from app.services.feature_extractor import extract_novelty_features
from app.services.novelty_predictor import predict_novelty
from app.services.retriever import retrieve_literature
from app.services.roadmap_generator import generate_roadmap

logger = logging.getLogger(__name__)


def run_full_pipeline(req: IdeaInputRequest) -> FullPipelineResponse:
    """Execute Stages 1 -> 2A -> 2B -> 3 -> 4A -> 4B -> 5 end to end."""
    analysis_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).isoformat()
    warnings: list[str] = []

    # Stage 1: Research Idea Decomposition
    logger.info("[%s] Stage 1: Decomposing research idea...", analysis_id)
    decomposition = decompose_idea(req.title, req.idea_text)
    warnings.extend(decomposition.warnings)

    # Stage 2A: Semantic Representation (V_P, V_O, V_M, V_T, V_F, V_g)
    logger.info("[%s] Stage 2A: Generating Sentence-BERT embeddings...", analysis_id)
    global_text = f"{req.title}. {req.idea_text}".strip(". ")
    comp_vecs = encode_components(
        problem=decomposition.problem_statement,
        objectives=decomposition.objectives,
        methodology=decomposition.methodology,
        technical_concepts=decomposition.technical_concepts,
        implementation_features=decomposition.implementation_features,
        global_text=global_text,
    )

    # Stage 2B: Hybrid Literature Retrieval
    logger.info("[%s] Stage 2B: Hybrid retrieval (alpha=%.2f)...", analysis_id, req.alpha)
    retrieval = retrieve_literature(
        query_text=global_text,
        query_vec=comp_vecs["g"],
        decomposition=decomposition,
        alpha=req.alpha,
        initial_top_k=req.initial_top_k,
        final_top_k=req.final_top_k,
        enable_live_apis=req.enable_live_apis,
        domain_filter=req.domain_filter,
    )

    # Stage 3: Anchor-Paper Exploration
    logger.info("[%s] Stage 3: Anchor-paper 1-hop exploration...", analysis_id)
    anchor_result = explore_anchor_papers(
        initial_ranked=retrieval.initial_candidates,
        query_vec=comp_vecs["g"],
        anchor_count=req.anchor_count,
        final_top_k=req.final_top_k,
        alpha=req.alpha,
        enable_live_apis=req.enable_live_apis,
    )
    warnings.extend(anchor_result.limitations)

    # Stage 4A: Component-Level Novelty Feature Extraction
    logger.info("[%s] Stage 4A: Extracting component-level novelty features...", analysis_id)
    evidence_pool = anchor_result.final_ranked_papers or retrieval.top_papers
    features, comp_sims = extract_novelty_features(comp_vecs, evidence_pool)

    # Stage 4B: Supervised ML Novelty Prediction
    logger.info("[%s] Stage 4B: Predicting novelty with trained ML model...", analysis_id)
    novelty_analysis = predict_novelty(features, comp_sims)

    # Stage 5: Implementation Roadmap Generator
    logger.info("[%s] Stage 5: Generating implementation roadmap...", analysis_id)
    roadmap = generate_roadmap(
        title=req.title,
        idea_text=req.idea_text,
        decomposition=decomposition,
        top_papers=evidence_pool,
        anchor_papers=anchor_result.anchor_papers,
        novelty=novelty_analysis,
    )
    warnings.extend(roadmap.warnings)

    response = FullPipelineResponse(
        analysis_id=analysis_id,
        title=req.title or "Untitled Research Idea",
        idea_text=req.idea_text,
        created_at=created_at,
        decomposition=decomposition,
        retrieval=retrieval,
        anchor_exploration=anchor_result,
        novelty_analysis=novelty_analysis,
        roadmap=roadmap,
        warnings=list(dict.fromkeys(w for w in warnings if w)),
    )

    try:
        save_analysis(
            {
                "analysis_id": analysis_id,
                "title": response.title,
                "idea_text": req.idea_text,
                "alpha": req.alpha,
                "initial_top_k": req.initial_top_k,
                "final_top_k": req.final_top_k,
                "decomposition": decomposition.model_dump(),
                "retrieval": retrieval.model_dump(),
                "anchor_exploration": anchor_result.model_dump(),
                "novelty_analysis": novelty_analysis.model_dump(),
                "roadmap": roadmap.model_dump(),
                "created_at": created_at,
            }
        )
    except Exception as exc:
        logger.warning("Failed to persist analysis %s: %s", analysis_id, exc)

    return response
