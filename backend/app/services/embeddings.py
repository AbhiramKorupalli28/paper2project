"""Stage 2A: Sentence-BERT Semantic Representation & Vector Store (ChromaDB + NumPy index)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

_MODEL_INSTANCE = None
_CHROMA_CLIENT = None
_CHROMA_COLLECTION = None
_NPY_INDEX: dict[str, Any] | None = None

COLLECTION_NAME = "paper2project_corpus"


def get_embedding_model():
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading Sentence-BERT model: %s", settings.EMBEDDING_MODEL)
        _MODEL_INSTANCE = SentenceTransformer(settings.EMBEDDING_MODEL, device="cpu")
    return _MODEL_INSTANCE


def encode_texts(texts: list[str], batch_size: int = 64, show_progress: bool = False) -> np.ndarray:
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    model = get_embedding_model()
    cleaned = [t.strip() if t and t.strip() else " " for t in texts]
    vecs = model.encode(
        cleaned,
        batch_size=batch_size,
        show_progress_bar=show_progress,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    return vecs.astype(np.float32)


def encode_components(
    problem: str,
    objectives: str,
    methodology: str,
    technical_concepts: str,
    implementation_features: str,
    global_text: str,
) -> dict[str, np.ndarray]:
    """Generate V_P, V_O, V_M, V_T, V_F, and V_g in one batched encode call."""
    texts = [
        problem,
        objectives,
        methodology,
        technical_concepts,
        implementation_features,
        global_text,
    ]
    vecs = encode_texts(texts, batch_size=6)
    return {
        "P": vecs[0],
        "O": vecs[1],
        "M": vecs[2],
        "T": vecs[3],
        "F": vecs[4],
        "g": vecs[5],
    }


def get_chroma_collection():
    global _CHROMA_CLIENT, _CHROMA_COLLECTION
    if _CHROMA_COLLECTION is None:
        import chromadb

        chroma_dir = Path(settings.VECTOR_STORE_DIR)
        chroma_dir.mkdir(parents=True, exist_ok=True)
        _CHROMA_CLIENT = chromadb.PersistentClient(path=str(chroma_dir))
        _CHROMA_COLLECTION = _CHROMA_CLIENT.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _CHROMA_COLLECTION


def get_npy_index_paths() -> tuple[Path, Path]:
    emb_dir = Path(settings.EMBEDDINGS_DIR)
    emb_dir.mkdir(parents=True, exist_ok=True)
    return emb_dir / "corpus_embeddings.npy", emb_dir / "corpus_paper_ids.json"


def load_npy_index(force_reload: bool = False) -> dict[str, Any] | None:
    global _NPY_INDEX
    if _NPY_INDEX is not None and not force_reload:
        return _NPY_INDEX
    vec_path, ids_path = get_npy_index_paths()
    if not vec_path.exists() or not ids_path.exists():
        return None
    vectors = np.load(str(vec_path)).astype(np.float32)
    with open(ids_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    paper_ids = meta["paper_ids"] if isinstance(meta, dict) else meta
    domains = meta.get("domains", []) if isinstance(meta, dict) else []
    _NPY_INDEX = {
        "vectors": vectors,
        "paper_ids": paper_ids,
        "domains": domains,
        "id_to_idx": {pid: idx for idx, pid in enumerate(paper_ids)},
    }
    return _NPY_INDEX


def index_corpus_status() -> dict[str, Any]:
    vec_path, ids_path = get_npy_index_paths()
    npy_count = 0
    dim = 0
    if vec_path.exists() and ids_path.exists():
        try:
            with open(ids_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            paper_ids = meta["paper_ids"] if isinstance(meta, dict) else meta
            npy_count = len(paper_ids)
            dim = int(meta.get("embedding_dim", 384)) if isinstance(meta, dict) else 384
        except Exception:
            pass
    chroma_count = 0
    try:
        chroma_count = get_chroma_collection().count()
    except Exception:
        pass
    return {
        "embedding_model": settings.EMBEDDING_MODEL,
        "numpy_index_count": npy_count,
        "embedding_dim": dim,
        "chromadb_count": chroma_count,
    }


def search_similar_papers(
    query_vec: np.ndarray,
    top_k: int = 40,
    domain_filter: str | None = None,
) -> list[tuple[str, float]]:
    """Return list of (paper_id, cosine_similarity) sorted descending."""
    q = np.asarray(query_vec, dtype=np.float32).reshape(-1)
    q_norm = np.linalg.norm(q)
    if q_norm > 0:
        q = q / q_norm

    # Prefer ChromaDB when populated and no custom fast-matrix needed
    try:
        col = get_chroma_collection()
        if col.count() > 0:
            where = {"domain": domain_filter} if domain_filter else None
            res = col.query(
                query_embeddings=[q.tolist()],
                n_results=min(top_k, col.count()),
                where=where,
            )
            ids = res.get("ids", [[]])[0]
            dists = res.get("distances", [[]])[0]
            # For cosine space in ChromaDB: distance = 1 - cosine_similarity
            return [(pid, float(max(0.0, min(1.0, 1.0 - d)))) for pid, d in zip(ids, dists)]
    except Exception as exc:
        logger.debug("ChromaDB search fell back to numpy index: %s", exc)

    idx = load_npy_index()
    if idx is None or len(idx["paper_ids"]) == 0:
        return []
    vecs = idx["vectors"]
    sims = vecs @ q
    if domain_filter and idx.get("domains"):
        mask = np.array([d == domain_filter for d in idx["domains"]], dtype=bool)
        sims = np.where(mask, sims, -1.0)
    k = min(top_k, len(sims))
    if k <= 0:
        return []
    top_idx = np.argpartition(sims, -k)[-k:]
    top_idx = top_idx[np.argsort(-sims[top_idx])]
    return [
        (idx["paper_ids"][i], float(max(0.0, min(1.0, sims[i]))))
        for i in top_idx
        if sims[i] >= 0.0
    ]


def get_paper_vectors(paper_ids: list[str], fallback_texts: dict[str, str] | None = None) -> dict[str, np.ndarray]:
    """Retrieve precomputed embeddings for paper_ids; encode missing ones on the fly."""
    out: dict[str, np.ndarray] = {}
    idx = load_npy_index()
    missing_ids: list[str] = []

    for pid in paper_ids:
        if idx and pid in idx["id_to_idx"]:
            out[pid] = idx["vectors"][idx["id_to_idx"][pid]]
        else:
            missing_ids.append(pid)

    if missing_ids and fallback_texts:
        texts = [fallback_texts.get(pid, "") for pid in missing_ids]
        valid_pairs = [(pid, t) for pid, t in zip(missing_ids, texts) if t.strip()]
        if valid_pairs:
            encoded = encode_texts([t for _, t in valid_pairs], batch_size=32)
            for (pid, _), vec in zip(valid_pairs, encoded):
                out[pid] = vec
    return out
