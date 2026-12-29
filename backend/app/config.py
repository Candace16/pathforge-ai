"""
PathForge AI — Application configuration via environment variables.

Connection strategy:
- DATABASE_URL: Supabase Session Pooler (port 5432) for the FastAPI application.
- DATABASE_URL_DIRECT: Supabase Direct connection for Alembic migrations/admin.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    # Supabase project
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    # Database: session pooler for FastAPI application
    DATABASE_URL: str = ""

    # Database: direct connection for Alembic migrations/admin
    DATABASE_URL_DIRECT: str = ""

    # Gemini Configuration
    GEMINI_API_KEY: str = ""
    TUTOR_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_MODEL: str = "gemini-3.6-flash"

    # Embedding configuration
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIMENSIONS: int = 384
    EMBEDDING_VERSION: str = "v2"
    BGE_QUERY_INSTRUCTION_ENABLED: bool = True

    # Prerequisite Impact Configuration
    PREREQUISITE_IMPACT_ALPHA: float = 0.5

    # ── Recommendation Engine (Phase 5) ──────────────────────────
    # Default weights for the explainable heuristic hybrid ranker.
    # All weights must sum to 1.0 when all factors are enabled.
    W_SEMANTIC: float = 0.15
    W_COVERAGE: float = 0.25
    W_PREREQ: float = 0.20
    W_DIFFICULTY: float = 0.15
    W_TIME: float = 0.10
    W_QUALITY: float = 0.10
    W_PREFERENCE: float = 0.05

    # Ablation toggles — set to False to disable a factor.
    # Disabled factors have their weight redistributed proportionally.
    USE_SEMANTIC: bool = True
    USE_COVERAGE: bool = True
    USE_PREREQ: bool = True
    USE_DIFFICULTY: bool = True
    USE_TIME: bool = True
    USE_QUALITY: bool = True
    USE_PREFERENCE: bool = True
    USE_REDUNDANCY: bool = True

    # Redundancy parameters
    REDUNDANCY_THRESHOLD: float = 0.90
    REDUNDANCY_PENALTY_FACTOR: float = 0.25

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


settings = Settings()
