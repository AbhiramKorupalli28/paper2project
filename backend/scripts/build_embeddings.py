"""Batch-generate Sentence-BERT embeddings for all papers in SQLite and store in NumPy + ChromaDB."""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import get_connection
from app.services.embeddings import (
    COLLECTION_NAME,
    encode_texts,
    get_chroma_collection,
    get_npy_index_paths,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("build_embeddings")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Sentence-BERT vector index for scholarly corpus.")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--chunk-size", type=int, default=512)
    parser.add_argument("--max-papers", type=int, default=0, help="0 = all papers in SQLite.")
    parser.add_argument("--skip-chroma", action="store_true", help="Only write fast .npy index.")
    args = parser.parse_args()

    t0 = time.time()
    with get_connection() as conn:
        query = "SELECT paper_id, title, abstract, domain, year, citation_count FROM papers ORDER BY paper_id"
        if args.max_papers > 0:
            query += f" LIMIT {int(args.max_papers)}"
        rows = conn.execute(query).fetchall()

    if not rows:
        logger.error("No papers found in SQLite. Run collect_corpus.py first.")
        sys.exit(1)

    total = len(rows)
    logger.info("Encoding %d papers with %s (batch_size=%d)...", total, settings.EMBEDDING_MODEL, args.batch_size)

    paper_ids: list[str] = []
    domains: list[str] = []
    all_vecs: list[np.ndarray] = []

    col = None
    if not args.skip_chroma:
        try:
            col = get_chroma_collection()
            existing = col.count()
            logger.info("ChromaDB collection '%s' currently has %d records.", COLLECTION_NAME, existing)
        except Exception as exc:
            logger.warning("ChromaDB init failed (%s); continuing with NumPy index only.", exc)
            col = None

    for start in range(0, total, args.chunk_size):
        chunk = rows[start : start + args.chunk_size]
        ids = [r["paper_id"] for r in chunk]
        texts = [f"{r['title']}. {(r['abstract'] or '')[:900]}" for r in chunk]
        doms = [r["domain"] or "Physical Sciences" for r in chunk]

        vecs = encode_texts(texts, batch_size=args.batch_size, show_progress=False)
        paper_ids.extend(ids)
        domains.extend(doms)
        all_vecs.append(vecs)

        if col is not None:
            try:
                metadatas = [
                    {
                        "domain": r["domain"] or "Physical Sciences",
                        "year": int(r["year"]) if r["year"] is not None else 0,
                        "citation_count": int(r["citation_count"]) if r["citation_count"] is not None else 0,
                    }
                    for r in chunk
                ]
                col.upsert(
                    ids=ids,
                    embeddings=vecs.tolist(),
                    metadatas=metadatas,
                )
            except Exception as exc:
                logger.warning("ChromaDB upsert failed at offset %d: %s", start, exc)

        done = min(start + args.chunk_size, total)
        elapsed = time.time() - t0
        rate = done / max(elapsed, 0.1)
        logger.info("  Encoded %d / %d papers (%.1f papers/sec)", done, total, rate)

    matrix = np.vstack(all_vecs).astype(np.float32)
    vec_path, ids_path = get_npy_index_paths()
    np.save(str(vec_path), matrix)
    meta = {
        "embedding_model": settings.EMBEDDING_MODEL,
        "embedding_dim": int(matrix.shape[1]),
        "count": int(matrix.shape[0]),
        "paper_ids": paper_ids,
        "domains": domains,
    }
    ids_path.write_text(json.dumps(meta), encoding="utf-8")

    logger.info(
        "Done! Saved %s (%s) and %s in %.1fs.",
        vec_path.name, matrix.shape, ids_path.name, time.time() - t0,
    )


if __name__ == "__main__":
    main()
