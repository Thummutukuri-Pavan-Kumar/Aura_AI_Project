
import asyncio

import pytest

from app.core.config import Settings
from app.llm.exceptions import LLMConfigurationError
from app.llm.factory import create_llm_provider
from app.llm.providers.gemini import GeminiProvider
from app.llm.providers.openai import OpenAIProvider


def test_factory_creates_openai_provider() -> None:
    config = Settings(
        _env_file=None,
        llm_provider="openai",
        openai_api_key="test-api-key",
    )

    provider = create_llm_provider(config)

    try:
        assert isinstance(provider, OpenAIProvider)
    finally:
        asyncio.run(provider.close())


def test_factory_creates_gemini_provider() -> None:
    config = Settings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="test-gemini-key",
    )

    provider = create_llm_provider(config)

    try:
        assert isinstance(provider, GeminiProvider)
    finally:
        asyncio.run(provider.close())


def test_factory_rejects_unsupported_provider() -> None:
    config = Settings(
        _env_file=None,
        llm_provider="unsupported",
    )

    with pytest.raises(LLMConfigurationError):
        create_llm_provider(config)


def test_openai_provider_rejects_missing_api_key() -> None:
    config = Settings(
        _env_file=None,
        openai_api_key="",
    )

    with pytest.raises(LLMConfigurationError):
        OpenAIProvider(config)


def test_gemini_provider_rejects_missing_api_key() -> None:
    config = Settings(
        _env_file=None,
        gemini_api_key="",
    )

    with pytest.raises(LLMConfigurationError):
        GeminiProvider(config)
