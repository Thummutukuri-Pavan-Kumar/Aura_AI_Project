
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

    jwt_secret_key: str = Field(
        default="",
        description="Secret used to sign JWT access tokens",
        repr=False,
    )

    jwt_algorithm: str = "HS256"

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

    openai_model: str = Field(
        default="gpt-6.2-sol",
        description="Default OpenAI model",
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
