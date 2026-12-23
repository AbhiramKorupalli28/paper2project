"""Scholarly API clients for OpenAlex, Semantic Scholar, and arXiv with caching & retries."""
from __future__ import annotations

import hashlib
import logging
import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.core.config import settings
from app.core.database import cache_get, cache_set
from app.utils.text_utils import (
    classify_domain,
    clean_abstract,
    normalize_doi,
    normalize_title,
    reconstruct_openalex_abstract,
    safe_int,
    validate_year,
)

logger = logging.getLogger(__name__)

OPENALEX_BASE = "https://api.openalex.org"
S2_BASE = "https://api.semanticscholar.org/graph/v1"
ARXIV_BASE = "https://export.arxiv.org/api/query"


def _make_cache_key(prefix: str, payload: str) -> str:
    digest = hashlib.sha256(f"{prefix}:{payload}".encode("utf-8")).hexdigest()
    return f"{prefix}:{digest[:24]}"


def _request_with_retry(
    client: httpx.Client,
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    max_retries: int = 3,
    backoff: float = 1.2,
) -> httpx.Response | None:
    for attempt in range(max_retries):
        try:
            resp = client.get(url, params=params, headers=headers)
            if resp.status_code == 200:
                return resp
            if resp.status_code in (429, 500, 502, 503, 504):
                wait = backoff * (2**attempt)
                logger.debug("HTTP %s for %s; sleeping %.1fs", resp.status_code, url, wait)
                time.sleep(wait)
                continue
            logger.debug("HTTP %s for %s", resp.status_code, url)
            return None
        except httpx.HTTPError as exc:
            wait = backoff * (2**attempt)
            logger.debug("Request error for %s: %s; retrying in %.1fs", url, exc, wait)
            time.sleep(wait)
    return None


def parse_openalex_work(work: dict[str, Any], hint_domain: str | None = None) -> dict[str, Any] | None:
    title = (work.get("title") or work.get("display_name") or "").strip()
    if not title:
        return None
    title_norm = normalize_title(title)
    if len(title_norm) < 4:
        return None

    oa_url = work.get("id") or ""
    oa_id = oa_url.rstrip("/").split("/")[-1] if oa_url else None
    doi = normalize_doi(work.get("doi"))
    abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
    year = validate_year(work.get("publication_year"))
    authors = [
        a.get("author", {}).get("display_name", "").strip()
        for a in (work.get("authorships") or [])
        if a.get("author", {}).get("display_name")
    ][:20]

    primary_topic = ""
    topic_domain = hint_domain
    pt = work.get("primary_topic") or {}
    if isinstance(pt, dict):
        primary_topic = pt.get("display_name") or ""
        dom_obj = pt.get("domain") or {}
        if not topic_domain and isinstance(dom_obj, dict):
            d_name = dom_obj.get("display_name")
            if d_name in ("Physical Sciences", "Health Sciences", "Life Sciences", "Social Sciences"):
                topic_domain = d_name

    primary_loc = work.get("primary_location") or {}
    source_obj = (primary_loc.get("source") or {}) if isinstance(primary_loc, dict) else {}
    venue = source_obj.get("display_name") or ""
    landing_url = (
        (primary_loc.get("landing_page_url") if isinstance(primary_loc, dict) else None)
        or (f"https://doi.org/{doi}" if doi else oa_url)
    )

    refs = []
    for ref in (work.get("referenced_works") or [])[:50]:
        if isinstance(ref, str) and ref:
            refs.append(ref.rstrip("/").split("/")[-1])

    domain = classify_domain(title, abstract, primary_topic, hint_domain=topic_domain)
    paper_id = f"oa:{oa_id}" if oa_id else (f"doi:{doi}" if doi else f"oa_h:{hashlib.md5(title_norm.encode()).hexdigest()[:12]}")

    return {
        "paper_id": paper_id,
        "source": "openalex",
        "title": title,
        "title_norm": title_norm,
        "abstract": abstract,
        "authors": authors,
        "year": year,
        "doi": doi,
        "primary_topic": primary_topic,
        "domain": domain,
        "citation_count": safe_int(work.get("cited_by_count"), default=0),
        "referenced_works": refs,
        "venue": venue,
        "source_url": landing_url or "",
        "openalex_id": oa_id,
        "arxiv_id": None,
        "s2_id": None,
    }


def search_openalex(
    query: str,
    per_page: int = 15,
    year_from: int = 2018,
    use_cache: bool = True,
) -> list[dict[str, Any]]:
    cache_key = _make_cache_key("oa_search", f"{query}|{per_page}|{year_from}")
    if use_cache:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    params: dict[str, Any] = {
        "search": query[:200],
        "per-page": min(per_page, 50),
        "filter": f"from_publication_date:{year_from}-01-01,has_abstract:true",
        "select": (
            "id,doi,title,publication_year,cited_by_count,authorships,"
            "primary_topic,primary_location,referenced_works,abstract_inverted_index"
        ),
    }
    if settings.OPENALEX_EMAIL:
        params["mailto"] = settings.OPENALEX_EMAIL
    if settings.OPENALEX_API_KEY:
        params["api_key"] = settings.OPENALEX_API_KEY

    papers: list[dict[str, Any]] = []
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = _request_with_retry(
            client,
            f"{OPENALEX_BASE}/works",
            params=params,
            headers={"User-Agent": "Paper2Project/1.0 (Research Prototype)"},
        )
        if resp:
            results = resp.json().get("results") or []
            for work in results:
                parsed = parse_openalex_work(work)
                if parsed:
                    papers.append(parsed)
    if use_cache and papers:
        cache_set(cache_key, papers)
    return papers


def fetch_openalex_works_by_ids(
    openalex_ids: list[str], max_items: int = 25, use_cache: bool = True
) -> list[dict[str, Any]]:
    """Fetch referenced OpenAlex works in one batched OR filter request."""
    clean_ids = [oid.replace("oa:", "").strip() for oid in openalex_ids if oid and oid.strip()]
    clean_ids = [oid for oid in clean_ids if oid.startswith("W")][:max_items]
    if not clean_ids:
        return []

    cache_key = _make_cache_key("oa_batch", "|".join(sorted(clean_ids)))
    if use_cache:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    params: dict[str, Any] = {
        "filter": f"openalex_id:{'|'.join(clean_ids)}",
        "per-page": min(len(clean_ids), 50),
        "select": (
            "id,doi,title,publication_year,cited_by_count,authorships,"
            "primary_topic,primary_location,referenced_works,abstract_inverted_index"
        ),
    }
    if settings.OPENALEX_EMAIL:
        params["mailto"] = settings.OPENALEX_EMAIL
    if settings.OPENALEX_API_KEY:
        params["api_key"] = settings.OPENALEX_API_KEY

    papers: list[dict[str, Any]] = []
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = _request_with_retry(
            client,
            f"{OPENALEX_BASE}/works",
            params=params,
            headers={"User-Agent": "Paper2Project/1.0 (Research Prototype)"},
        )
        if resp:
            for work in resp.json().get("results") or []:
                parsed = parse_openalex_work(work)
                if parsed:
                    papers.append(parsed)
    if use_cache and papers:
        cache_set(cache_key, papers)
    return papers


def fetch_openalex_citing_works(
    openalex_id: str, limit: int = 10, use_cache: bool = True
) -> list[dict[str, Any]]:
    """Fetch 1-hop works that cite the given OpenAlex work ID."""
    oid = openalex_id.replace("oa:", "").strip()
    if not oid.startswith("W"):
        return []
    cache_key = _make_cache_key("oa_cites", f"{oid}|{limit}")
    if use_cache:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    params: dict[str, Any] = {
        "filter": f"cites:{oid}",
        "sort": "cited_by_count:desc",
        "per-page": min(limit, 25),
        "select": (
            "id,doi,title,publication_year,cited_by_count,authorships,"
            "primary_topic,primary_location,referenced_works,abstract_inverted_index"
        ),
    }
    if settings.OPENALEX_EMAIL:
        params["mailto"] = settings.OPENALEX_EMAIL
    if settings.OPENALEX_API_KEY:
        params["api_key"] = settings.OPENALEX_API_KEY

    papers: list[dict[str, Any]] = []
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = _request_with_retry(
            client,
            f"{OPENALEX_BASE}/works",
            params=params,
            headers={"User-Agent": "Paper2Project/1.0 (Research Prototype)"},
        )
        if resp:
            for work in resp.json().get("results") or []:
                parsed = parse_openalex_work(work)
                if parsed:
                    papers.append(parsed)
    if use_cache and papers:
        cache_set(cache_key, papers)
    return papers


def search_arxiv(
    query: str, max_results: int = 10, use_cache: bool = True
) -> list[dict[str, Any]]:
    cache_key = _make_cache_key("arxiv_search", f"{query}|{max_results}")
    if use_cache:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    params = {
        "search_query": f"all:{query[:160]}",
        "start": 0,
        "max_results": min(max_results, 25),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    papers: list[dict[str, Any]] = []
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = _request_with_retry(client, ARXIV_BASE, params=params)
        if not resp:
            return []
        try:
            root = ET.fromstring(resp.text)
        except ET.ParseError:
            return []
        ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
        for entry in root.findall("atom:entry", ns):
            title_el = entry.find("atom:title", ns)
            summary_el = entry.find("atom:summary", ns)
            id_el = entry.find("atom:id", ns)
            pub_el = entry.find("atom:published", ns)
            title = " ".join((title_el.text or "").split()) if title_el is not None else ""
            if not title:
                continue
            abstract = clean_abstract(summary_el.text if summary_el is not None else "")
            url = (id_el.text or "").strip() if id_el is not None else ""
            arxiv_id = url.rstrip("/").split("/")[-1] if url else None
            year = validate_year((pub_el.text or "")[:4]) if pub_el is not None else None
            authors = [
                (a.find("atom:name", ns).text or "").strip()
                for a in entry.findall("atom:author", ns)
                if a.find("atom:name", ns) is not None
            ][:20]
            doi_el = entry.find("arxiv:doi", ns)
            doi = normalize_doi(doi_el.text) if doi_el is not None else None
            cat_el = entry.find("atom:category", ns)
            primary_topic = cat_el.attrib.get("term", "") if cat_el is not None else ""
            papers.append(
                {
                    "paper_id": f"arxiv:{arxiv_id}" if arxiv_id else f"arxiv_h:{hashlib.md5(title.encode()).hexdigest()[:12]}",
                    "source": "arxiv",
                    "title": title,
                    "title_norm": normalize_title(title),
                    "abstract": abstract,
                    "authors": authors,
                    "year": year,
                    "doi": doi,
                    "primary_topic": primary_topic,
                    "domain": classify_domain(title, abstract, primary_topic),
                    "citation_count": None,
                    "referenced_works": [],
                    "venue": "arXiv",
                    "source_url": url,
                    "openalex_id": None,
                    "arxiv_id": arxiv_id,
                    "s2_id": None,
                }
            )
    if use_cache and papers:
        cache_set(cache_key, papers)
    return papers


def search_semantic_scholar(
    query: str, limit: int = 10, use_cache: bool = True
) -> list[dict[str, Any]]:
    cache_key = _make_cache_key("s2_search", f"{query}|{limit}")
    if use_cache:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    headers: dict[str, str] = {"User-Agent": "Paper2Project/1.0"}
    if settings.SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY

    params = {
        "query": query[:200],
        "limit": min(limit, 25),
        "fields": "paperId,title,abstract,year,authors,citationCount,externalIds,venue,url,fieldsOfStudy",
    }
    papers: list[dict[str, Any]] = []
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = _request_with_retry(
            client, f"{S2_BASE}/paper/search", params=params, headers=headers, max_retries=2
        )
        if not resp:
            return []
        for item in resp.json().get("data") or []:
            title = (item.get("title") or "").strip()
            if not title:
                continue
            ext = item.get("externalIds") or {}
            doi = normalize_doi(ext.get("DOI"))
            arxiv_id = ext.get("ArXiv")
            s2_id = item.get("paperId")
            abstract = clean_abstract(item.get("abstract"))
            authors = [a.get("name", "").strip() for a in (item.get("authors") or []) if a.get("name")][:20]
            fields = item.get("fieldsOfStudy") or []
            primary_topic = fields[0] if fields else ""
            papers.append(
                {
                    "paper_id": f"s2:{s2_id}" if s2_id else f"s2_h:{hashlib.md5(title.encode()).hexdigest()[:12]}",
                    "source": "semantic_scholar",
                    "title": title,
                    "title_norm": normalize_title(title),
                    "abstract": abstract,
                    "authors": authors,
                    "year": validate_year(item.get("year")),
                    "doi": doi,
                    "primary_topic": primary_topic,
                    "domain": classify_domain(title, abstract, primary_topic),
                    "citation_count": safe_int(item.get("citationCount"), default=None),
                    "referenced_works": [],
                    "venue": item.get("venue") or "",
                    "source_url": item.get("url") or (f"https://doi.org/{doi}" if doi else ""),
                    "openalex_id": None,
                    "arxiv_id": arxiv_id,
                    "s2_id": s2_id,
                }
            )
    if use_cache and papers:
        cache_set(cache_key, papers)
    return papers
