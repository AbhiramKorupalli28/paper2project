"""Text preprocessing, metadata standardization, and validation utilities."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

VALID_DOMAINS = (
    "Physical Sciences",
    "Health Sciences",
    "Life Sciences",
    "Social Sciences",
)

DOMAIN_KEYWORDS = {
    "Health Sciences": [
        "clinical", "patient", "hospital", "medicine", "medical", "disease",
        "diagnosis", "therapy", "treatment", "cardiac", "cancer", "oncology",
        "radiology", "surgery", "epidemiology", "public health", "diabetes",
        "drug", "pharmac", "nursing", "health", "biomedical", "mri", "ct scan",
    ],
    "Life Sciences": [
        "protein", "gene", "genome", "genomic", "cell", "cellular", "biology",
        "biological", "species", "ecology", "ecosystem", "evolution", "molecular",
        "enzyme", "rna", "dna", "microbiome", "agriculture", "crop", "plant",
        "neuroscience", "biodiversity", "bacteria", "virus", "crispr", "photosynthesis",
    ],
    "Social Sciences": [
        "education", "student", "economic", "economics", "policy", "social",
        "society", "psychology", "cognitive", "behavior", "behaviour", "governance",
        "political", "sociology", "urban", "market", "finance", "inequality",
        "survey", "employment", "teacher", "law", "ethics", "humanities", "media",
    ],
    "Physical Sciences": [
        "quantum", "physics", "material", "chemistry", "chemical", "algorithm",
        "neural network", "machine learning", "deep learning", "transformer",
        "robotics", "astrophysics", "semiconductor", "optics", "laser", "battery",
        "catalyst", "fluid", "thermodynamic", "mathematics", "computer", "cipher",
        "sensor", "satellite", "energy", "solar", "polymer", "graphene", "graph",
    ],
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_WS_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")
_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)


def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    cleaned = _DOI_PREFIX_RE.sub("", str(doi).strip()).strip().lower()
    if not cleaned or not cleaned.startswith("10."):
        return None
    return cleaned


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    text = unicodedata.normalize("NFKD", str(title)).encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = _HTML_TAG_RE.sub(" ", text)
    text = _NON_ALNUM_RE.sub(" ", text)
    return _MULTI_WS_RE.sub(" ", text).strip()


def clean_abstract(abstract: str | None) -> str:
    if not abstract:
        return ""
    text = str(abstract)
    text = _HTML_TAG_RE.sub(" ", text)
    # Remove common JATS/arXiv prefixes
    text = re.sub(r"^\s*abstract\s*[:.\-]?\s*", "", text, flags=re.IGNORECASE)
    text = text.replace("\n", " ").replace("\r", " ").replace("\t", " ")
    text = _MULTI_WS_RE.sub(" ", text).strip()
    return text


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    max_pos = -1
    for positions in inverted_index.values():
        if isinstance(positions, list) and positions:
            m = max(positions)
            if m > max_pos:
                max_pos = m
    if max_pos < 0 or max_pos > 5000:
        return ""
    words = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        if isinstance(positions, list):
            for pos in positions:
                if 0 <= pos <= max_pos:
                    words[pos] = word
    return clean_abstract(" ".join(w for w in words if w))


def validate_year(year: Any, min_year: int = 1950, max_year: int = 2027) -> int | None:
    if year is None:
        return None
    try:
        y = int(year)
        if min_year <= y <= max_year:
            return y
    except (ValueError, TypeError):
        pass
    return None


def classify_domain(
    title: str,
    abstract: str,
    topic: str = "",
    hint_domain: str | None = None,
) -> str:
    if hint_domain and hint_domain in VALID_DOMAINS:
        return hint_domain
    text = f"{title} {topic} {abstract[:500]}".lower()
    scores: dict[str, int] = {d: 0 for d in VALID_DOMAINS}
    for domain, kws in DOMAIN_KEYWORDS.items():
        for kw in kws:
            if kw in text:
                scores[domain] += 1
    best_domain = max(scores, key=lambda d: scores[d])
    if scores[best_domain] == 0:
        return "Physical Sciences"
    return best_domain


def safe_int(value: Any, default: int | None = None) -> int | None:
    if value is None:
        return default
    try:
        v = int(value)
        return max(0, v)
    except (ValueError, TypeError):
        return default


def extract_keywords(text: str, max_keywords: int = 12) -> list[str]:
    """Lightweight stopword-filtered keyword extractor used for fallback/query expansion."""
    stopwords = {
        "the", "and", "for", "that", "with", "this", "from", "are", "was", "were",
        "have", "has", "had", "not", "but", "can", "will", "would", "could", "should",
        "using", "use", "used", "based", "into", "over", "under", "between", "through",
        "their", "there", "these", "those", "which", "while", "where", "when", "what",
        "how", "more", "most", "such", "also", "been", "being", "than", "then", "them",
        "they", "its", "our", "out", "all", "any", "each", "both", "about", "across",
        "per", "via", "may", "might", "must", "only", "very", "well", "many", "much",
        "system", "approach", "method", "model", "data", "results", "paper", "study",
        "research", "proposed", "propose", "novel", "new", "work", "develop", "design",
        "build", "create", "implement", "improve", "analysis", "framework", "tool",
        "project", "application", "users", "user", "able", "make", "help", "better",
    }
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,}", text.lower())
    freq: dict[str, int] = {}
    for w in words:
        if w not in stopwords and not w.isdigit():
            freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))
    return [w for w, _ in ranked[:max_keywords]]
