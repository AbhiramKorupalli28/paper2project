"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]  # paper2project/backend
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME: str = "Paper2Project: AI-Based Idea Novelty Predictor & Implementation Planner"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = os.getenv("APP_ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # LLM configuration
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "auto").lower()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.1")

    # Scholarly APIs
    OPENALEX_EMAIL: str = os.getenv("OPENALEX_EMAIL", "").strip()
    OPENALEX_API_KEY: str = os.getenv("OPENALEX_API_KEY", "").strip()
    SEMANTIC_SCHOLAR_API_KEY: str = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()

    # Embeddings & Storage
    EMBEDDING_MODEL: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    DATASETS_DIR: Path = BASE_DIR / "datasets"
    EMBEDDINGS_DIR: Path = BASE_DIR / "embeddings"
    VECTOR_STORE_DIR: Path = Path(
        os.getenv("VECTOR_STORE_DIR", str(BASE_DIR / "embeddings" / "chroma_db"))
    )
    SQLITE_DB_PATH: Path = Path(
        os.getenv("SQLITE_DB_PATH", str(BASE_DIR / "datasets" / "paper2project.db"))
    )
    TRAINED_MODELS_DIR: Path = BASE_DIR / "trained_models"
    EXPERIMENTS_DIR: Path = BASE_DIR / "experiments"
    RESEARCH_DIR: Path = PROJECT_ROOT / "research"

    # Retrieval defaults
    DEFAULT_ALPHA: float = float(os.getenv("DEFAULT_ALPHA", "0.65"))
    DEFAULT_INITIAL_TOP_K: int = int(os.getenv("DEFAULT_INITIAL_TOP_K", "30"))
    DEFAULT_FINAL_TOP_K: int = int(os.getenv("DEFAULT_FINAL_TOP_K", "10"))
    DEFAULT_ANCHOR_COUNT: int = int(os.getenv("DEFAULT_ANCHOR_COUNT", "3"))

    # CORS
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    ]


settings = Settings()
for d in (
    settings.DATASETS_DIR,
    settings.EMBEDDINGS_DIR,
    settings.VECTOR_STORE_DIR,
    settings.TRAINED_MODELS_DIR,
    settings.EXPERIMENTS_DIR,
):
    d.mkdir(parents=True, exist_ok=True)
