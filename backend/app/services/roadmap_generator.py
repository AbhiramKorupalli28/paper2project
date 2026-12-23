"""Stage 5: Implementation Roadmap Generator (LLM with evidence-grounded fallback)."""
from __future__ import annotations

import logging
from typing import Any

from app.schemas.pipeline import (
    DecompositionResult,
    DevelopmentStage,
    NoveltyAnalysisResult,
    PaperRecord,
    RoadmapResult,
)
from app.services.llm_service import generate_json, get_last_llm_error

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are a senior AI/ML research architect. Generate a specific, realistic implementation roadmap "
    "grounded strictly in the provided research idea, retrieved papers, anchor papers, ML novelty prediction, "
    "and identified research gaps. Return ONLY a valid JSON object with exact keys: "
    "research_gap_analysis (string), suggested_approach (string), "
    "technology_stack (object mapping category strings to string arrays), "
    "system_components (array of objects with 'name' and 'responsibility'), "
    "development_stages (array of objects with 'stage', 'duration', 'tasks' array, 'deliverable'), "
    "expected_outcomes (array of strings). Never claim absolute novelty or fabricate citations."
)


def _fallback_roadmap(
    title: str,
    idea_text: str,
    decomposition: DecompositionResult,
    top_papers: list[PaperRecord],
    anchor_papers: list[PaperRecord],
    novelty: NoveltyAnalysisResult,
) -> RoadmapResult:
    pred = novelty.prediction
    weakest = sorted(novelty.component_similarities, key=lambda c: c.max_similarity)
    top_gap = weakest[0] if weakest else None
    strongest_overlap = weakest[-1] if weakest else None

    paper_refs = [f"'{p.title}' ({p.year or 'n.d.'})" for p in top_papers[:3]]
    anchor_refs = [f"'{p.title}' ({p.year or 'n.d.'})" for p in anchor_papers[:2]]

    gap_text = (
        f"Based on the trained {pred.model_name} classifier (predicted class: {pred.predicted_label}, "
        f"calibrated score: {pred.novelty_score:.1f}/100) and component-level comparison against "
        f"{novelty.features.corpus_neighbor_count} retrieved works, the most distinctive component is "
        f"{top_gap.label if top_gap else 'N/A'} (max similarity {top_gap.max_similarity:.2f}), whereas "
        f"{strongest_overlap.label if strongest_overlap else 'N/A'} shows the highest overlap "
        f"(max similarity {strongest_overlap.max_similarity:.2f}). Key reference papers include: "
        f"{'; '.join(paper_refs) if paper_refs else 'none retrieved'}. "
        f"Retrieved neighborhood citation density averages {novelty.features.citation_density:.1f} citations/paper."
    )

    approach_text = (
        f"Position '{title or idea_text[:70]}' explicitly around the under-covered "
        f"{top_gap.label if top_gap else 'methodology'} dimension while benchmarking against anchor works "
        f"{'; '.join(anchor_refs) if anchor_refs else 'from the literature pool'}. "
        f"Adopt a controlled baseline-vs-proposed experimental design addressing: {decomposition.objectives}"
    )

    kws_lower = " ".join(decomposition.keywords).lower()
    ml_libs = ["Python 3.11+", "PyTorch", "Scikit-learn", "NumPy", "Pandas"]
    if any(k in kws_lower for k in ("bert", "llm", "transformer", "nlp", "text")):
        ml_libs.extend(["Hugging Face Transformers", "Sentence-Transformers"])
    if any(k in kws_lower for k in ("graph", "gnn", "citation", "network")):
        ml_libs.extend(["NetworkX", "PyTorch Geometric"])
    if any(k in kws_lower for k in ("image", "vision", "mri", "ct", "cnn")):
        ml_libs.extend(["torchvision", "OpenCV"])

    tech_stack = {
        "Backend & API": ["Python", "FastAPI", "Pydantic", "Uvicorn"],
        "ML & NLP": ml_libs,
        "Data & Storage": ["SQLite / PostgreSQL", "ChromaDB", "Pandas / Parquet"],
        "Frontend & Reporting": ["React", "Vite", "Tailwind CSS", "PDF Export"],
        "Experiment Tracking": ["Git", "JSON/CSV Metric Logs", "pytest"],
    }

    components = [
        {"name": "Data Ingestion & Cleaning", "responsibility": f"Collect, deduplicate, and validate domain datasets aligned with: {decomposition.domain_estimate}."},
        {"name": "Core Modeling Engine", "responsibility": f"Implement proposed approach: {decomposition.methodology[:140]}"},
        {"name": "Baseline Comparison Module", "responsibility": "Reproduce established baseline methods derived from the retrieved anchor papers for fair ablation."},
        {"name": "Evaluation & Error Analysis", "responsibility": "Compute domain-appropriate quantitative metrics, statistical significance, and failure-case inspection."},
        {"name": "Interactive Demo / API", "responsibility": f"Expose prototype features: {decomposition.implementation_features[:140]}"},
    ]

    stages = [
        DevelopmentStage(
            stage="Phase 1: Literature Review & Baseline Selection",
            duration="Weeks 1–2",
            tasks=[
                f"Review anchor papers ({', '.join(a.title[:40] for a in anchor_papers[:2]) or 'top retrieved papers'}).",
                "Document exact datasets, evaluation metrics, and reported limitations.",
                "Freeze reproducible train/validation/test splits to prevent leakage.",
            ],
            deliverable="Literature synthesis table and baseline specification.",
        ),
        DevelopmentStage(
            stage="Phase 2: Data Pipeline & Preprocessing",
            duration="Weeks 3–4",
            tasks=[
                "Acquire and audit real domain datasets with missing-value and duplicate checks.",
                f"Implement feature/representation pipeline covering: {', '.join(decomposition.keywords[:4]) or 'core inputs'}.",
                "Generate dataset quality report.",
            ],
            deliverable="Cleaned dataset + automated preprocessing script.",
        ),
        DevelopmentStage(
            stage="Phase 3: Core Implementation & Ablations",
            duration="Weeks 5–8",
            tasks=[
                "Implement baseline model(s) and verify initial benchmark scores.",
                f"Build the proposed system targeting {top_gap.label if top_gap else 'key research gap'}.",
                "Run systematic ablation studies isolating each methodological contribution.",
            ],
            deliverable="Working model pipeline + ablation results table.",
        ),
        DevelopmentStage(
            stage="Phase 4: Integration, Testing & Reporting",
            duration="Weeks 9–10",
            tasks=[
                "Integrate backend inference service and user-facing interface.",
                "Validate end-to-end tests and document failure modes.",
                "Compile reproducible experiment logs and final technical report.",
            ],
            deliverable="End-to-end runnable application + research report.",
        ),
    ]

    outcomes = [
        f"Reproducible experimental pipeline addressing: {decomposition.problem_statement[:120]}",
        f"Quantitative comparison against baselines across independent test splits (targeting gap in {top_gap.label if top_gap else 'core component'}).",
        "Cleaned, documented dataset and ablation study logs (CSV/JSON).",
        "Working prototype application with documented limitations and future work.",
    ]

    return RoadmapResult(
        research_gap_analysis=gap_text,
        suggested_approach=approach_text,
        technology_stack=tech_stack,
        system_components=components,
        development_stages=stages,
        expected_outcomes=outcomes,
        generation_mode="nlp_fallback",
        model_used="evidence-grounded-template",
        warnings=[
            (
                f"LLM call failed ({get_last_llm_error()}). Roadmap was synthesized directly from the actual retrieved papers, component similarities, and ML prediction."
                if get_last_llm_error()
                else (
                    "No LLM API key (GEMINI_API_KEY / OPENAI_API_KEY) or Ollama server was detected. "
                    "Roadmap was synthesized directly from the actual retrieved papers, component similarities, and ML prediction."
                )
            )
        ],
    )


def generate_roadmap(
    title: str,
    idea_text: str,
    decomposition: DecompositionResult,
    top_papers: list[PaperRecord],
    anchor_papers: list[PaperRecord],
    novelty: NoveltyAnalysisResult,
) -> RoadmapResult:
    paper_summary = "\n".join(
        f"- [{p.year or 'n.d.'}] {p.title} (cites={p.citation_count}, hybrid={p.hybrid_score:.2f})"
        for p in top_papers[:8]
    )
    anchor_summary = "\n".join(
        f"- [{p.year or 'n.d.'}] {p.title} (cites={p.citation_count})"
        for p in anchor_papers[:3]
    )
    gap_summary = "\n".join(
        f"- {g.component} [{g.severity}]: {g.description}" for g in novelty.research_gaps
    )

    prompt = (
        f"Research Title: {title or 'Untitled'}\n"
        f"Original Idea: {idea_text}\n\n"
        f"Decomposed Components:\n"
        f"- P (Problem): {decomposition.problem_statement}\n"
        f"- O (Objectives): {decomposition.objectives}\n"
        f"- M (Methodology): {decomposition.methodology}\n"
        f"- T (Technical Concepts): {decomposition.technical_concepts}\n"
        f"- F (Implementation Features): {decomposition.implementation_features}\n\n"
        f"Top Retrieved Literature:\n{paper_summary}\n\n"
        f"Anchor Papers:\n{anchor_summary}\n\n"
        f"ML Novelty Prediction ({novelty.prediction.model_name}): "
        f"{novelty.prediction.predicted_label} (score={novelty.prediction.novelty_score}/100)\n"
        f"Component Similarities:\n"
        + "\n".join(
            f"- {c.label} ({c.component}): max={c.max_similarity:.2f}, mean={c.mean_similarity:.2f}"
            for c in novelty.component_similarities
        )
        + f"\n\nIdentified Research Gaps:\n{gap_summary}\n\n"
        "Generate a specific, actionable implementation roadmap."
    )

    data, provider, model_used = generate_json(prompt, SYSTEM_INSTRUCTION)
    if data:
        raw_stages = data.get("development_stages") or []
        stages: list[DevelopmentStage] = []
        for s in raw_stages:
            if isinstance(s, dict):
                stages.append(
                    DevelopmentStage(
                        stage=str(s.get("stage", "Stage")),
                        duration=str(s.get("duration", "")),
                        tasks=[str(t) for t in (s.get("tasks") or []) if str(t).strip()],
                        deliverable=str(s.get("deliverable", "")),
                    )
                )
        raw_comps = data.get("system_components") or []
        comps = [
            {
                "name": str(c.get("name", "Component")),
                "responsibility": str(c.get("responsibility", "")),
            }
            for c in raw_comps
            if isinstance(c, dict)
        ]
        tech = data.get("technology_stack")
        if not isinstance(tech, dict):
            tech = {}
        tech_clean = {
            str(k): [str(x) for x in v] if isinstance(v, list) else [str(v)]
            for k, v in tech.items()
        }
        return RoadmapResult(
            research_gap_analysis=str(data.get("research_gap_analysis", "")).strip(),
            suggested_approach=str(data.get("suggested_approach", "")).strip(),
            technology_stack=tech_clean,
            system_components=comps,
            development_stages=stages,
            expected_outcomes=[str(x) for x in (data.get("expected_outcomes") or []) if str(x).strip()],
            generation_mode=provider,
            model_used=model_used,
            warnings=[],
        )

    return _fallback_roadmap(title, idea_text, decomposition, top_papers, anchor_papers, novelty)
