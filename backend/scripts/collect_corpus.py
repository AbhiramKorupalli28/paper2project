"""Collect, clean, deduplicate, and audit the scholarly literature corpus (target: 10,000 papers).

Uses OpenAlex official API with cursor pagination across the 4 top-level research domains:
  - Physical Sciences (OpenAlex domain ID: D3) -> target 2,500
  - Health Sciences   (OpenAlex domain ID: D4) -> target 2,500
  - Life Sciences     (OpenAlex domain ID: D1) -> target 2,500
  - Social Sciences   (OpenAlex domain ID: D2) -> target 2,500

Publication window: 2018-2026, has_abstract:true.
All records are real scholarly metadata returned directly by OpenAlex.
Generates:
  - SQLite database: backend/datasets/paper2project.db
  - JSON report:     backend/datasets/corpus_quality_report.json
  - Markdown report: research/dataset_documentation/corpus_quality_report.md
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import init_db, upsert_papers
from app.services.scholarly_clients import parse_openalex_work
from app.utils.text_utils import normalize_title

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("collect_corpus")

OPENALEX_DOMAINS = [
    ("Physical Sciences", "https://openalex.org/domains/3"),
    ("Health Sciences", "https://openalex.org/domains/4"),
    ("Life Sciences", "https://openalex.org/domains/1"),
    ("Social Sciences", "https://openalex.org/domains/2"),
]

# Diverse high-signal seed queries per domain so we collect genuinely rich, varied literature
DOMAIN_QUERIES = {
    "Physical Sciences": [
        "machine learning deep neural networks",
        "quantum computing error correction",
        "renewable energy battery materials",
        "robotics autonomous navigation computer vision",
    ],
    "Health Sciences": [
        "clinical diagnosis deep learning medical imaging",
        "cancer immunotherapy treatment outcomes",
        "cardiovascular disease epidemiology risk factors",
        "public health telemedicine mental health",
    ],
    "Life Sciences": [
        "protein structure prediction bioinformatics",
        "CRISPR gene editing genomics",
        "climate change biodiversity ecology",
        "sustainable agriculture crop yield microbiome",
    ],
    "Social Sciences": [
        "artificial intelligence education learning outcomes",
        "economic inequality labor market policy",
        "urban mobility sustainability governance",
        "social media misinformation psychology behavior",
    ],
}


def fetch_domain_papers(
    client: httpx.Client,
    domain_name: str,
    domain_id: str,
    target_count: int,
    year_from: int = 2018,
    year_to: int = 2026,
    seen_dois: set[str] | None = None,
    seen_titles: set[str] | None = None,
) -> tuple[list[dict[str, Any]], int, int]:
    """Fetch real OpenAlex works for a single domain with cursor pagination."""
    seen_dois = seen_dois if seen_dois is not None else set()
    seen_titles = seen_titles if seen_titles is not None else set()

    collected: list[dict[str, Any]] = []
    raw_count = 0
    dups_removed = 0
    queries = DOMAIN_QUERIES.get(domain_name, [""])
    per_query_target = max(1, (target_count + len(queries) - 1) // len(queries))

    select_fields = (
        "id,doi,title,publication_year,cited_by_count,authorships,"
        "primary_topic,primary_location,referenced_works,abstract_inverted_index"
    )
    headers = {"User-Agent": "Paper2Project/1.0 (Academic Research Corpus Builder)"}

    for q in queries:
        if len(collected) >= target_count:
            break
        q_collected = 0
        page = 1
        max_pages = 5

        while q_collected < per_query_target and len(collected) < target_count and page <= max_pages:
            params: dict[str, Any] = {
                "search": q,
                "filter": (
                    f"primary_topic.domain.id:{domain_id},"
                    f"publication_year:{year_from}-{year_to},"
                    f"has_abstract:true,language:en"
                ),
                "per-page": 200,
                "page": page,
                "select": select_fields,
            }
            if settings.OPENALEX_EMAIL:
                params["mailto"] = settings.OPENALEX_EMAIL
            if settings.OPENALEX_API_KEY:
                params["api_key"] = settings.OPENALEX_API_KEY

            resp = None
            for attempt in range(4):
                try:
                    r = client.get("https://api.openalex.org/works", params=params, headers=headers)
                    if r.status_code == 200:
                        resp = r
                        break
                    if r.status_code in (429, 500, 502, 503, 504):
                        wait = 1.5 * (2**attempt)
                        logger.warning("[%s] HTTP %s, sleeping %.1fs", domain_name, r.status_code, wait)
                        time.sleep(wait)
                        continue
                    logger.warning("[%s] HTTP %s for query '%s' page=%d", domain_name, r.status_code, q, page)
                    break
                except httpx.HTTPError as exc:
                    wait = 1.5 * (2**attempt)
                    logger.warning("[%s] Network error (%s), retrying in %.1fs", domain_name, exc, wait)
                    time.sleep(wait)

            if not resp:
                break

            payload = resp.json()
            results = payload.get("results") or []
            if not results:
                break

            for work in results:
                raw_count += 1
                parsed = parse_openalex_work(work, hint_domain=domain_name)
                if not parsed:
                    continue
                if len(parsed.get("abstract", "")) < 40:
                    continue
                doi = parsed.get("doi")
                tnorm = normalize_title(parsed.get("title", ""))
                if (doi and doi in seen_dois) or (tnorm and tnorm in seen_titles):
                    dups_removed += 1
                    continue
                if doi:
                    seen_dois.add(doi)
                if tnorm:
                    seen_titles.add(tnorm)
                collected.append(parsed)
                q_collected += 1
                if len(collected) >= target_count or q_collected >= per_query_target:
                    break

            if len(results) < 200:
                break
            page += 1
            time.sleep(0.15)

        logger.info(
            "  [%s] Query '%s' -> +%d unique (domain total: %d/%d)",
            domain_name, q[:40], q_collected, len(collected), target_count,
        )

    return collected, raw_count, dups_removed


def build_quality_report(
    papers: list[dict[str, Any]],
    total_raw: int,
    dups_removed: int,
    target_total: int,
    limitations: list[str],
) -> dict[str, Any]:
    n = len(papers)
    missing_abs = sum(1 for p in papers if not p.get("abstract"))
    missing_doi = sum(1 for p in papers if not p.get("doi"))
    missing_authors = sum(1 for p in papers if not p.get("authors"))
    missing_refs = sum(1 for p in papers if not p.get("referenced_works"))
    missing_cits = sum(1 for p in papers if p.get("citation_count") is None)

    domain_dist = dict(Counter(p.get("domain", "Unknown") for p in papers))
    year_dist = {str(k): v for k, v in sorted(Counter(p.get("year") for p in papers if p.get("year")).items())}
    source_dist = dict(Counter(p.get("source", "unknown") for p in papers))

    word_counts = [len((p.get("abstract") or "").split()) for p in papers if p.get("abstract")]
    cit_counts = [int(p["citation_count"]) for p in papers if p.get("citation_count") is not None]

    def stats(arr: list[int]) -> dict[str, float]:
        if not arr:
            return {"min": 0, "max": 0, "mean": 0, "median": 0, "p90": 0}
        a = np.asarray(arr, dtype=np.float64)
        return {
            "min": float(np.min(a)),
            "max": float(np.max(a)),
            "mean": round(float(np.mean(a)), 2),
            "median": float(np.median(a)),
            "p90": round(float(np.percentile(a, 90)), 2),
        }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": source_dist,
        "target_unique_papers": target_total,
        "total_collected_records": total_raw,
        "unique_papers_after_deduplication": n,
        "duplicate_records_removed": dups_removed,
        "missing_values": {
            "missing_abstracts": missing_abs,
            "missing_dois": missing_doi,
            "missing_authors": missing_authors,
            "missing_references": missing_refs,
            "missing_citation_counts": missing_cits,
        },
        "domain_distribution": domain_dist,
        "publication_year_distribution": year_dist,
        "abstract_word_count_stats": stats(word_counts),
        "citation_count_stats": stats(cit_counts),
        "limitations": limitations,
    }


def save_markdown_report(report: dict[str, Any], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mv = report["missing_values"]
    wc = report["abstract_word_count_stats"]
    cc = report["citation_count_stats"]

    lines = [
        "# Scholarly Literature Corpus Quality Report",
        "",
        f"Generated: `{report['generated_at']}`",
        "",
        "## Summary",
        "| Metric | Value |",
        "|---|---:|",
        f"| Target unique papers | {report['target_unique_papers']:,} |",
        f"| Total raw records collected | {report['total_collected_records']:,} |",
        f"| Unique papers after deduplication | {report['unique_papers_after_deduplication']:,} |",
        f"| Duplicate records removed (DOI + title) | {report['duplicate_records_removed']:,} |",
        f"| Missing abstracts | {mv['missing_abstracts']:,} |",
        f"| Missing DOIs | {mv['missing_dois']:,} |",
        f"| Missing authors | {mv['missing_authors']:,} |",
        f"| Missing references | {mv['missing_references']:,} |",
        f"| Missing citation counts | {mv['missing_citation_counts']:,} |",
        "",
        "## Domain Distribution",
        "| Domain | Papers |",
        "|---|---:|",
    ]
    for dom, cnt in report["domain_distribution"].items():
        lines.append(f"| {dom} | {cnt:,} |")

    lines.extend(["", "## Publication Year Distribution", "| Year | Papers |", "|---|---:|"])
    for yr, cnt in report["publication_year_distribution"].items():
        lines.append(f"| {yr} | {cnt:,} |")

    lines.extend([
        "",
        "## Statistics",
        f"- **Abstract word count**: min={wc['min']}, median={wc['median']}, mean={wc['mean']}, p90={wc['p90']}, max={wc['max']}",
        f"- **Citation count**: min={cc['min']}, median={cc['median']}, mean={cc['mean']}, p90={cc['p90']}, max={cc['max']}",
        "",
        "## Sources & Limitations",
        f"- Sources: {report['sources']}",
    ])
    for lim in report.get("limitations") or []:
        lines.append(f"- {lim}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect scholarly corpus from OpenAlex.")
    parser.add_argument("--per-domain", type=int, default=1500, help="Target unique papers per domain (default 1500 -> 6000 total; use 2500 for 10,000).")
    parser.add_argument("--year-from", type=int, default=2018)
    parser.add_argument("--year-to", type=int, default=2026)
    args = parser.parse_args()

    init_db()
    target_total = args.per_domain * len(OPENALEX_DOMAINS)
    logger.info("Starting real OpenAlex corpus collection (target: %d/domain, %d total)...", args.per_domain, target_total)

    all_papers: list[dict[str, Any]] = []
    seen_dois: set[str] = set()
    seen_titles: set[str] = set()
    total_raw = 0
    total_dups = 0
    limitations: list[str] = []

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        for domain_name, domain_id in OPENALEX_DOMAINS:
            papers, raw, dups = fetch_domain_papers(
                client=client,
                domain_name=domain_name,
                domain_id=domain_id,
                target_count=args.per_domain,
                year_from=args.year_from,
                year_to=args.year_to,
                seen_dois=seen_dois,
                seen_titles=seen_titles,
            )
            total_raw += raw
            total_dups += dups
            if papers:
                upsert_papers(papers)
                all_papers.extend(papers)
            if len(papers) < args.per_domain:
                limitations.append(
                    f"{domain_name}: collected {len(papers)}/{args.per_domain} unique papers from OpenAlex within query/page limits."
                )

    if len(all_papers) < target_total:
        limitations.append(
            f"Final unique corpus size is {len(all_papers)} vs requested target {target_total}."
        )
    limitations.append(
        "Primary bulk corpus sourced from OpenAlex API (with live arXiv and Semantic Scholar enrichment enabled at query time)."
    )

    report = build_quality_report(all_papers, total_raw, total_dups, target_total, limitations)
    json_path = Path(settings.DATASETS_DIR) / "corpus_quality_report.json"
    md_path = Path(settings.RESEARCH_DIR) / "dataset_documentation" / "corpus_quality_report.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    save_markdown_report(report, md_path)

    logger.info("Corpus collection complete: %d unique papers saved to SQLite.", len(all_papers))
    logger.info("Quality report written to %s and %s", json_path, md_path)


if __name__ == "__main__":
    main()
