"""Pydantic schemas for Paper2Project API requests and responses."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class IdeaInputRequest(BaseModel):
    title: str = Field("", max_length=300, description="Optional research title")
    idea_text: str = Field(..., min_length=10, max_length=6000, description="Unstructured research idea")
    alpha: float = Field(0.65, ge=0.0, le=1.0, description="Semantic vs citation weight (alpha)")
    initial_top_k: int = Field(30, ge=10, le=100, description="Initial candidate pool size")
    final_top_k: int = Field(10, ge=3, le=30, description="Final displayed results")
    anchor_count: int = Field(3, ge=1, le=5, description="Number of anchor papers for 1-hop expansion")
    enable_live_apis: bool = Field(True, description="Also query live OpenAlex/arXiv APIs if local corpus misses")
    domain_filter: str | None = Field(None, description="Optional domain filter")


class DecomposeRequest(BaseModel):
    title: str = Field("", max_length=300)
    idea_text: str = Field(..., min_length=10, max_length=6000)


class DecompositionResult(BaseModel):
    problem_statement: str
    objectives: str
    methodology: str
    technical_concepts: str
    implementation_features: str
    keywords: list[str] = []
    domain_estimate: str = "Physical Sciences"
    generation_mode: str = "llm"  # gemini | openai | ollama | nlp_fallback
    model_used: str = ""
    warnings: list[str] = []


class PaperRecord(BaseModel):
    paper_id: str
    source: str
    title: str
    authors: list[str] = []
    year: int | None = None
    abstract: str = ""
    doi: str | None = None
    primary_topic: str = ""
    domain: str = ""
    citation_count: int | None = None
    referenced_works: list[str] = []
    venue: str = ""
    source_url: str = ""
    semantic_score: float = 0.0
    citation_score: float = 0.0
    recency_score: float = 0.0
    cocitation_score: float = 0.0
    hybrid_score: float = 0.0
    final_score: float = 0.0
    origin: str = "initial_retrieval"  # initial_retrieval | anchor | citation_expansion | reference_expansion
    is_anchor: bool = False
    anchor_relation: str | None = None


class RetrievalResult(BaseModel):
    alpha: float
    initial_top_k: int
    final_top_k: int
    corpus_size_searched: int
    live_api_used: bool = False
    live_api_added: int = 0
    scoring_formula: str = "S_hybrid = alpha * S_sem + (1 - alpha) * S_cit"
    citation_formula: str = (
        "S_cit = 0.7 * norm_log_citations + 0.3 * recency_score (where norm_log_citations uses log1p(citations))"
    )
    initial_candidates: list[PaperRecord] = []
    top_papers: list[PaperRecord] = []


class CitationEdge(BaseModel):
    source_id: str
    target_id: str
    relation: str  # cites | referenced_by | co_citation
    weight: float = 1.0


class AnchorExplorationResult(BaseModel):
    anchor_papers: list[PaperRecord] = []
    discovered_papers: list[PaperRecord] = []
    final_ranked_papers: list[PaperRecord] = []
    edges: list[CitationEdge] = []
    cocitation_available: bool = False
    cocitation_pairs_count: int = 0
    limitations: list[str] = []


class ComponentSimilarity(BaseModel):
    component: str  # P, O, M, T, F
    label: str
    max_similarity: float
    mean_similarity: float
    novelty_signal: float  # 1 - max_similarity (higher = less covered)
    closest_paper_title: str = ""
    closest_paper_id: str = ""


class NoveltyFeatures(BaseModel):
    p_max_sim: float
    p_mean_sim: float
    o_max_sim: float
    o_mean_sim: float
    m_max_sim: float
    m_mean_sim: float
    t_max_sim: float
    t_mean_sim: float
    f_max_sim: float
    f_mean_sim: float
    overall_max_sim: float
    overall_mean_sim: float
    citation_density: float
    log_citation_density: float
    avg_year: float
    year_spread: float
    corpus_neighbor_count: int


class NoveltyPrediction(BaseModel):
    predicted_class: int
    predicted_label: str
    novelty_score: float  # 0-100 calibrated from ML class probabilities
    probabilities: dict[str, float] = {}
    model_name: str = ""
    model_version: str = ""
    dataset_source: str = ""
    is_trained_ml: bool = True
    disclaimer: str = (
        "This prediction estimates relative novelty against the retrieved scholarly literature "
        "and trained ML benchmark. It does not prove absolute scientific novelty."
    )


class ResearchGap(BaseModel):
    component: str
    severity: str  # high | moderate | low
    description: str
    evidence: str


class NoveltyAnalysisResult(BaseModel):
    component_similarities: list[ComponentSimilarity] = []
    features: NoveltyFeatures
    prediction: NoveltyPrediction
    research_gaps: list[ResearchGap] = []


class DevelopmentStage(BaseModel):
    stage: str
    duration: str
    tasks: list[str] = []
    deliverable: str = ""


class RoadmapResult(BaseModel):
    research_gap_analysis: str
    suggested_approach: str
    technology_stack: dict[str, list[str]] = {}
    system_components: list[dict[str, str]] = []
    development_stages: list[DevelopmentStage] = []
    expected_outcomes: list[str] = []
    generation_mode: str = "llm"
    model_used: str = ""
    warnings: list[str] = []


class FullPipelineResponse(BaseModel):
    analysis_id: str
    title: str
    idea_text: str
    created_at: str
    decomposition: DecompositionResult
    retrieval: RetrievalResult
    anchor_exploration: AnchorExplorationResult
    novelty_analysis: NoveltyAnalysisResult
    roadmap: RoadmapResult
    warnings: list[str] = []


class RoadmapRequest(BaseModel):
    title: str = ""
    idea_text: str
    decomposition: dict[str, Any]
    top_papers: list[dict[str, Any]] = []
    anchor_papers: list[dict[str, Any]] = []
    novelty_analysis: dict[str, Any]
