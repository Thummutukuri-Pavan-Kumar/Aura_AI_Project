
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized application configuration."""

    app_name: str = "AURA AI"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        description="Allowed browser origins for frontend access",
    )
    log_level: str = "INFO"

    database_url: str = Field(
        default="",
        description="PostgreSQL development database URL",
        repr=False,
    )

    test_database_url: str = Field(
        default="",
        description="Dedicated PostgreSQL test database URL",
        repr=False,
    )

    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis broker connection URL for Celery",
        repr=False,
    )

    jwt_secret_key: str = Field(
        default="",
        description="Secret used to sign JWT access tokens",
        repr=False,
    )

    jwt_algorithm: str = "HS256"
    google_client_id: str = Field(
        default="",
        description="Google OAuth web application client ID",
        repr=False,
    )

    access_token_expire_minutes: int = Field(
        default=15,
        gt=0,
        le=60,
    )

    # LLM provider configuration
    llm_provider: str = Field(
        default="openai",
        description="Active LLM provider",
    )

    openai_api_key: str = Field(
        default="",
        description="OpenAI API key",
        repr=False,
    )

    gemini_api_key: str = Field(
        default="",
        description="Google Gemini API key",
        repr=False,
    )

    openai_model: str = Field(
        default="gpt-6.2-sol",
        description="Default OpenAI model",
    )

    gemini_llm_model: str = Field(
        default="gemini-2.5-flash-lite",
        min_length=1,
        description="Default Gemini LLM model",
    )

    llm_timeout_seconds: float = Field(
        default=60.0,
        gt=0,
        le=300,
    )

    llm_max_output_tokens: int = Field(
        default=1024,
        gt=0,
    )

    # LLM context management
    llm_max_input_tokens: int = Field(
        default=12_000,
        gt=0,
    )

    llm_tokenizer_encoding: str = Field(
        default="o200k_base",
        min_length=1,
    )

    llm_token_safety_margin: float = Field(
        default=0.10,
        ge=0,
        lt=0.5,
    )

    # Document embedding configuration
    embedding_provider: str = Field(
        default="openai",
        description="Active document embedding provider",
    )

    embedding_model: str = Field(
        default="text-embedding-3-small",
        min_length=1,
    )

    gemini_embedding_model: str = Field(
        default="gemini-embedding-001",
        min_length=1,
    )

    embedding_dimensions: int = Field(
        default=1536,
        gt=0,
    )

    embedding_batch_size: int = Field(
        default=100,
        gt=0,
        le=2048,
    )

    embedding_timeout_seconds: float = Field(
        default=60.0,
        gt=0,
        le=300,
    )
        # RAG retrieval configuration
    retrieval_top_k: int = Field(
        default=5,
        gt=0,
        le=50,
        description="Maximum number of document chunks retrieved per query",
    )

    retrieval_min_similarity: float = Field(
        default=0.25,
        ge=-1.0,
        le=1.0,
        description="Minimum cosine similarity for a retrieved document chunk",
    )
    retrieval_context_max_tokens: int = Field(
        default=3000,
        gt=0,
        le=12000,
        description="Maximum token budget for retrieved document excerpts",
    )

    # Document upload and storage configuration
    document_storage_dir: Path = Field(
        default=BACKEND_ROOT / "storage" / "documents",
        description="Private directory used to store uploaded documents",
        repr=False,
    )

    document_max_size_bytes: int = Field(
        default=20 * 1024 * 1024,
        gt=0,
        description="Maximum permitted document upload size in bytes",
    )

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()


settings = get_settings()
