"""Stage 1: Research Idea Decomposition (LLM with deterministic NLP fallback)."""
from __future__ import annotations

import logging
import re

from app.schemas.pipeline import DecompositionResult
from app.services.llm_service import generate_json, get_last_llm_error
from app.utils.text_utils import VALID_DOMAINS, classify_domain, extract_keywords

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are a senior scientific research analyst. Decompose an unstructured research idea "
    "strictly into a valid JSON object with the exact keys: "
    "problem_statement, objectives, methodology, technical_concepts, implementation_features, "
    "keywords (array of 6-12 short technical terms), domain_estimate (one of: "
    "'Physical Sciences', 'Health Sciences', 'Life Sciences', 'Social Sciences'). "
    "Be specific, grounded strictly in the user's input, and never invent citations or results."
)


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 3]


def _pick_matching(sentences: list[str], cues: list[str], fallback: str) -> str:
    matched = [s for s in sentences if any(c in s.lower() for c in cues)]
    if matched:
        return " ".join(matched)
    return fallback


def _deterministic_decompose(title: str, idea_text: str) -> DecompositionResult:
    combined = f"{title}. {idea_text}".strip(". ")
    sentences = _split_sentences(idea_text)
    keywords = extract_keywords(combined, max_keywords=12)
    domain = classify_domain(title, idea_text)

    first_sent = sentences[0] if sentences else combined
    kw_str = ", ".join(keywords[:8]) if keywords else "domain-specific techniques"

    problem = _pick_matching(
        sentences,
        ["problem", "challenge", "limit", "lack", "gap", "fail", "struggle", "difficult", "cost", "slow", "issue"],
        f"Address the core research challenge stated in: {first_sent}",
    )
    objectives = _pick_matching(
        sentences,
        ["aim", "objective", "goal", "improve", "reduce", "increase", "detect", "predict", "enable", "achieve", "target"],
        f"Design, implement, and empirically evaluate a solution for '{title or first_sent[:80]}' focusing on {kw_str}.",
    )
    methodology = _pick_matching(
        sentences,
        ["using", "method", "model", "algorithm", "pipeline", "framework", "train", "combine", "hybrid", "architecture", "approach"],
        f"Apply an iterative experimental methodology centered on {kw_str}, with controlled baselines and quantitative validation.",
    )
    tech_concepts = _pick_matching(
        sentences,
        ["transformer", "bert", "cnn", "rnn", "gnn", "graph", "quantum", "llm", "neural", "learning", "sensor", "iot", "blockchain", "crispr", "genom", "protein", "clinical", "policy", "survey"],
        f"Key technical concepts extracted from the idea: {kw_str}.",
    )
    features = _pick_matching(
        sentences,
        ["dashboard", "app", "api", "interface", "alert", "real-time", "realtime", "report", "export", "visualiz", "deploy", "system", "module", "monitor"],
        f"Modular prototype integrating data ingestion, core analysis ({', '.join(keywords[:4]) or 'core model'}), evaluation metrics, and user-facing reporting.",
    )

    last_err = get_last_llm_error()
    warnings = [
        f"LLM call failed ({last_err}). Fell back to deterministic extractive NLP."
        if last_err
        else (
            "No LLM API key (GEMINI_API_KEY / OPENAI_API_KEY) or local Ollama server was detected. "
            "Decomposition used deterministic extractive NLP. Configure an LLM in .env for deeper semantic decomposition."
        )
    ]
    if len(idea_text.split()) < 20:
        warnings.append(
            "Input research idea is brief (< 20 words). Adding more context about methodology and target dataset will improve retrieval and novelty estimation."
        )

    return DecompositionResult(
        problem_statement=problem,
        objectives=objectives,
        methodology=methodology,
        technical_concepts=tech_concepts,
        implementation_features=features,
        keywords=keywords,
        domain_estimate=domain,
        generation_mode="nlp_fallback",
        model_used="deterministic-extractive-nlp",
        warnings=warnings,
    )


def decompose_idea(title: str, idea_text: str) -> DecompositionResult:
    """Decompose an unstructured research idea into P, O, M, T, F components."""
    title_clean = (title or "").strip()
    idea_clean = (idea_text or "").strip()
    if not idea_clean:
        raise ValueError("Research idea text cannot be empty.")

    prompt = (
        f"Research Title: {title_clean or 'Untitled'}\n\n"
        f"Research Idea Description:\n{idea_clean}\n\n"
        "Decompose this research idea into the 5 structured components (P, O, M, T, F). "
        "If the input is vague, state clearly what is implied and note what needs refinement."
    )

    data, provider, model_used = generate_json(prompt, SYSTEM_INSTRUCTION)
    if data:
        warnings: list[str] = []
        if len(idea_clean.split()) < 20:
            warnings.append(
                "Input idea is brief (< 20 words). Results may be less specific than with a detailed abstract-length description."
            )
        domain = str(data.get("domain_estimate", "")).strip()
        if domain not in VALID_DOMAINS:
            domain = classify_domain(title_clean, idea_clean)
        raw_kw = data.get("keywords", [])
        keywords = (
            [str(k).strip() for k in raw_kw if str(k).strip()][:12]
            if isinstance(raw_kw, list)
            else extract_keywords(f"{title_clean} {idea_clean}", 10)
        )
        return DecompositionResult(
            problem_statement=str(data.get("problem_statement", "")).strip()
            or "Problem statement not clearly specified in input.",
            objectives=str(data.get("objectives", "")).strip()
            or "Objectives not clearly specified in input.",
            methodology=str(data.get("methodology", "")).strip()
            or "Methodology not clearly specified in input.",
            technical_concepts=str(data.get("technical_concepts", "")).strip()
            or ", ".join(keywords),
            implementation_features=str(data.get("implementation_features", "")).strip()
            or "Implementation features not clearly specified in input.",
            keywords=keywords,
            domain_estimate=domain,
            generation_mode=provider,
            model_used=model_used,
            warnings=warnings,
        )

    return _deterministic_decompose(title_clean, idea_clean)
