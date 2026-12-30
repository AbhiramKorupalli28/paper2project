"""FastAPI REST routes exposing all 5 stages and the complete Paper2Project pipeline."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.core.config import settings
from app.core.database import get_analysis, get_corpus_stats, list_analyses
from app.schemas.pipeline import (
    DecomposeRequest,
    DecompositionResult,
    FullPipelineResponse,
    IdeaInputRequest,
    NoveltyAnalysisResult,
    RoadmapRequest,
    RoadmapResult,
)
from app.services.decomposer import decompose_idea
from app.services.embeddings import index_corpus_status
from app.services.llm_service import get_active_llm_status
from app.services.novelty_predictor import get_model_status
from app.services.pdf_parser import MAX_PDF_BYTES, extract_idea_from_pdf
from app.services.pipeline_service import run_full_pipeline
from app.services.report_service import build_pdf_report

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Paper2Project"])


@router.get("/health")
def health_check() -> dict[str, Any]:
    corpus_info: dict[str, Any] = {"total_papers": 0}
    vec_info: dict[str, Any] = {"embedding_model": settings.EMBEDDING_MODEL, "numpy_index_count": 0, "chromadb_count": 0}
    model_info: dict[str, Any] = {"loaded": False}
    try:
        corpus_info = get_corpus_stats()
    except Exception as exc:
        logger.warning("Health corpus check failed: %s", exc)
    try:
        vec_info = index_corpus_status()
    except Exception as exc:
        logger.warning("Health vector index check failed: %s", exc)
    try:
        model_info = get_model_status()
    except Exception as exc:
        logger.warning("Health novelty model check failed: %s", exc)
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "llm": get_active_llm_status(),
        "corpus": corpus_info,
        "vector_index": vec_info,
        "novelty_model": model_info,
    }


@router.get("/corpus/stats")
def corpus_stats() -> dict[str, Any]:
    stats = get_corpus_stats()
    quality_path = Path(settings.DATASETS_DIR) / "corpus_quality_report.json"
    quality_report = None
    if quality_path.exists():
        try:
            with open(quality_path, "r", encoding="utf-8") as f:
                quality_report = json.load(f)
        except Exception:
            pass
    return {
        "corpus": stats,
        "vector_index": index_corpus_status(),
        "quality_report": quality_report,
    }


@router.get("/experiments/summary")
def experiments_summary() -> dict[str, Any]:
    exp_dir = Path(settings.EXPERIMENTS_DIR)
    out: dict[str, Any] = {}
    for name in ("retrieval_evaluation.json", "novelty_model_evaluation.json"):
        p = exp_dir / name
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    out[name.replace(".json", "")] = json.load(f)
            except Exception:
                pass
    return out


@router.post("/stage1/decompose", response_model=DecompositionResult)
def api_decompose(req: DecomposeRequest) -> DecompositionResult:
    try:
        return decompose_idea(req.title, req.idea_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/pipeline/extract-pdf")
async def api_extract_pdf(file: UploadFile = File(...)) -> dict[str, Any]:
    filename = file.filename or "idea.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported.")
    data = await file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF file exceeds the 10 MB size limit.")
    try:
        return extract_idea_from_pdf(data, filename=filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/pipeline/analyze", response_model=FullPipelineResponse)
def api_run_pipeline(req: IdeaInputRequest) -> FullPipelineResponse:
    try:
        return run_full_pipeline(req)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Pipeline failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Pipeline error: {exc}") from exc


@router.get("/analyses")
def api_list_analyses(limit: int = Query(20, ge=1, le=100)) -> list[dict[str, Any]]:
    return list_analyses(limit=limit)


@router.get("/analyses/{analysis_id}")
def api_get_analysis(analysis_id: str) -> dict[str, Any]:
    record = get_analysis(analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    return record


@router.get("/analyses/{analysis_id}/report.pdf")
def api_download_pdf_report(analysis_id: str) -> Response:
    record = get_analysis(analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    pdf_bytes = build_pdf_report(record)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="paper2project_report_{analysis_id}.pdf"'
        },
    )


@router.post("/stage5/roadmap", response_model=RoadmapResult)
def api_generate_roadmap(req: RoadmapRequest) -> RoadmapResult:
    from app.schemas.pipeline import PaperRecord
    from app.services.roadmap_generator import generate_roadmap

    dec = DecompositionResult(**req.decomposition)
    nov = NoveltyAnalysisResult(**req.novelty_analysis)
    top_p = [PaperRecord(**p) for p in req.top_papers]
    anc_p = [PaperRecord(**p) for p in req.anchor_papers]
    return generate_roadmap(req.title, req.idea_text, dec, top_p, anc_p, nov)
