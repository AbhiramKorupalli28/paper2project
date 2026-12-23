"""SQLite persistence layer for the scholarly corpus, API cache, and pipeline analyses."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.core.config import settings


def get_db_path() -> Path:
    path = Path(settings.SQLITE_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(get_db_path()), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS papers (
                paper_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                title_norm TEXT NOT NULL,
                abstract TEXT,
                authors_json TEXT,
                year INTEGER,
                doi TEXT,
                primary_topic TEXT,
                domain TEXT,
                citation_count INTEGER,
                referenced_works_json TEXT,
                venue TEXT,
                source_url TEXT,
                openalex_id TEXT,
                arxiv_id TEXT,
                s2_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_papers_doi ON papers(doi);
            CREATE INDEX IF NOT EXISTS idx_papers_title_norm ON papers(title_norm);
            CREATE INDEX IF NOT EXISTS idx_papers_domain ON papers(domain);
            CREATE INDEX IF NOT EXISTS idx_papers_year ON papers(year);
            CREATE INDEX IF NOT EXISTS idx_papers_citations ON papers(citation_count);

            CREATE TABLE IF NOT EXISTS analyses (
                analysis_id TEXT PRIMARY KEY,
                title TEXT,
                idea_text TEXT NOT NULL,
                alpha REAL,
                initial_top_k INTEGER,
                final_top_k INTEGER,
                decomposition_json TEXT,
                retrieval_json TEXT,
                anchor_json TEXT,
                novelty_json TEXT,
                roadmap_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS api_cache (
                cache_key TEXT PRIMARY KEY,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def row_to_paper(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "paper_id": row["paper_id"],
        "source": row["source"],
        "title": row["title"],
        "abstract": row["abstract"] or "",
        "authors": json.loads(row["authors_json"]) if row["authors_json"] else [],
        "year": row["year"],
        "doi": row["doi"],
        "primary_topic": row["primary_topic"] or "",
        "domain": row["domain"] or "Physical Sciences",
        "citation_count": row["citation_count"],
        "referenced_works": (
            json.loads(row["referenced_works_json"])
            if row["referenced_works_json"]
            else []
        ),
        "venue": row["venue"] or "",
        "source_url": row["source_url"] or "",
        "openalex_id": row["openalex_id"],
        "arxiv_id": row["arxiv_id"],
        "s2_id": row["s2_id"],
    }


def upsert_papers(papers: list[dict[str, Any]]) -> int:
    if not papers:
        return 0
    sql = """
        INSERT OR REPLACE INTO papers (
            paper_id, source, title, title_norm, abstract, authors_json,
            year, doi, primary_topic, domain, citation_count,
            referenced_works_json, venue, source_url,
            openalex_id, arxiv_id, s2_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    rows = [
        (
            p["paper_id"],
            p.get("source", "openalex"),
            p["title"],
            p["title_norm"],
            p.get("abstract", ""),
            json.dumps(p.get("authors", [])),
            p.get("year"),
            p.get("doi"),
            p.get("primary_topic", ""),
            p.get("domain", "Physical Sciences"),
            p.get("citation_count"),
            json.dumps(p.get("referenced_works", [])),
            p.get("venue", ""),
            p.get("source_url", ""),
            p.get("openalex_id"),
            p.get("arxiv_id"),
            p.get("s2_id"),
        )
        for p in papers
    ]
    with get_connection() as conn:
        conn.executemany(sql, rows)
    return len(rows)


def get_papers_by_ids(paper_ids: list[str]) -> dict[str, dict[str, Any]]:
    if not paper_ids:
        return {}
    result: dict[str, dict[str, Any]] = {}
    # SQLite parameter limit safety (chunks of 500)
    with get_connection() as conn:
        for i in range(0, len(paper_ids), 500):
            chunk = paper_ids[i : i + 500]
            placeholders = ",".join("?" for _ in chunk)
            cur = conn.execute(
                f"SELECT * FROM papers WHERE paper_id IN ({placeholders})", chunk
            )
            for row in cur.fetchall():
                result[row["paper_id"]] = row_to_paper(row)
    return result


def get_corpus_count() -> int:
    init_db()
    with get_connection() as conn:
        cur = conn.execute("SELECT COUNT(*) AS cnt FROM papers")
        return int(cur.fetchone()["cnt"])


def get_corpus_stats() -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) AS cnt FROM papers").fetchone()["cnt"]
        by_domain = {
            r["domain"] or "Unknown": r["cnt"]
            for r in conn.execute(
                "SELECT domain, COUNT(*) AS cnt FROM papers GROUP BY domain ORDER BY cnt DESC"
            ).fetchall()
        }
        by_year = {
            str(r["year"] or "Unknown"): r["cnt"]
            for r in conn.execute(
                "SELECT year, COUNT(*) AS cnt FROM papers GROUP BY year ORDER BY year"
            ).fetchall()
        }
        by_source = {
            r["source"] or "Unknown": r["cnt"]
            for r in conn.execute(
                "SELECT source, COUNT(*) AS cnt FROM papers GROUP BY source ORDER BY cnt DESC"
            ).fetchall()
        }
    return {
        "total_papers": int(total),
        "by_domain": by_domain,
        "by_year": by_year,
        "by_source": by_source,
    }


def cache_get(cache_key: str) -> Any | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT response_json FROM api_cache WHERE cache_key = ?", (cache_key,)
        ).fetchone()
        if row:
            return json.loads(row["response_json"])
    return None


def cache_set(cache_key: str, value: Any) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO api_cache (cache_key, response_json, created_at) VALUES (?, ?, ?)",
            (cache_key, json.dumps(value), now),
        )


def save_analysis(record: dict[str, Any]) -> None:
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO analyses (
                analysis_id, title, idea_text, alpha, initial_top_k, final_top_k,
                decomposition_json, retrieval_json, anchor_json, novelty_json,
                roadmap_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["analysis_id"],
                record.get("title", ""),
                record["idea_text"],
                record.get("alpha"),
                record.get("initial_top_k"),
                record.get("final_top_k"),
                json.dumps(record.get("decomposition")),
                json.dumps(record.get("retrieval")),
                json.dumps(record.get("anchor_exploration")),
                json.dumps(record.get("novelty_analysis")),
                json.dumps(record.get("roadmap")),
                record["created_at"],
            ),
        )


def get_analysis(analysis_id: str) -> dict[str, Any] | None:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE analysis_id = ?", (analysis_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "analysis_id": row["analysis_id"],
            "title": row["title"],
            "idea_text": row["idea_text"],
            "alpha": row["alpha"],
            "initial_top_k": row["initial_top_k"],
            "final_top_k": row["final_top_k"],
            "decomposition": json.loads(row["decomposition_json"]) if row["decomposition_json"] else None,
            "retrieval": json.loads(row["retrieval_json"]) if row["retrieval_json"] else None,
            "anchor_exploration": json.loads(row["anchor_json"]) if row["anchor_json"] else None,
            "novelty_analysis": json.loads(row["novelty_json"]) if row["novelty_json"] else None,
            "roadmap": json.loads(row["roadmap_json"]) if row["roadmap_json"] else None,
            "created_at": row["created_at"],
        }


def list_analyses(limit: int = 20) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT analysis_id, title, idea_text, novelty_json, created_at FROM analyses ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    items = []
    for r in rows:
        nov = json.loads(r["novelty_json"]) if r["novelty_json"] else {}
        pred = nov.get("prediction", {}) if isinstance(nov, dict) else {}
        items.append(
            {
                "analysis_id": r["analysis_id"],
                "title": r["title"],
                "idea_preview": (r["idea_text"] or "")[:160],
                "novelty_label": pred.get("predicted_label"),
                "novelty_score": pred.get("novelty_score"),
                "created_at": r["created_at"],
            }
        )
    return items
