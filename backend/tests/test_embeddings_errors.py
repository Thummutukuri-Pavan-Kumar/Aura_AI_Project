
import importlib
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
    EmbeddingConnectionError,
    EmbeddingProviderError,
    EmbeddingProviderRequestError,
    EmbeddingQuotaExceededError,
    EmbeddingRateLimitError,
    EmbeddingTimeoutError,
)
from app.embeddings.providers.openai import OpenAIEmbeddingProvider


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def embedding_config() -> Settings:
    return Settings(
        _env_file=None,
        openai_api_key="test-api-key",
        embedding_model="test-embedding-model",
        embedding_dimensions=3,
        embedding_batch_size=2,
    )


@pytest.fixture
def mock_provider(
    embedding_config: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[OpenAIEmbeddingProvider, SimpleNamespace]:
    client = SimpleNamespace(
        embeddings=SimpleNamespace(create=AsyncMock()),
        close=AsyncMock(),
    )

    monkeypatch.setattr(
        "app.embeddings.providers.openai.AsyncOpenAI",
        lambda **kwargs: client,
    )

    provider = OpenAIEmbeddingProvider(config=embedding_config)

    return provider, client


def make_response() -> SimpleNamespace:
    return SimpleNamespace(
        data=[
            SimpleNamespace(
                index=0,
                embedding=[0.1, 0.2, 0.3],
            )
        ],
        model="test-embedding-model",
        usage=SimpleNamespace(total_tokens=5),
    )


def test_provider_rejects_missing_api_key() -> None:
    config = Settings(
        _env_file=None,
        openai_api_key="",
    )

    with pytest.raises(EmbeddingAuthenticationError):
        OpenAIEmbeddingProvider(config=config)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("api_exception_name", "expected_exception"),
    [
        ("AuthenticationError", EmbeddingAuthenticationError),
        ("RateLimitError", EmbeddingRateLimitError),
        ("APITimeoutError", EmbeddingTimeoutError),
        ("APIConnectionError", EmbeddingConnectionError),
        ("BadRequestError", EmbeddingProviderRequestError),
        ("APIStatusError", EmbeddingProviderError),
    ],
)
async def test_openai_errors_are_translated(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
    monkeypatch: pytest.MonkeyPatch,
    api_exception_name: str,
    expected_exception: type[Exception],
) -> None:
    provider, client = mock_provider
    provider_module = importlib.import_module(
        "app.embeddings.providers.openai"
    )

    class FakeAPIError(Exception):
        status_code = 500

    monkeypatch.setattr(
        provider_module,
        api_exception_name,
        FakeAPIError,
    )

    client.embeddings.create.side_effect = FakeAPIError(
        "Simulated OpenAI API failure"
    )

    with pytest.raises(expected_exception):
        await provider.embed(["Test document"])


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error_code", "expected_exception"),
    [
        ("insufficient_quota", EmbeddingQuotaExceededError),
        ("billing_hard_limit_reached", EmbeddingQuotaExceededError),
        (None, EmbeddingRateLimitError),
    ],
)
async def test_openai_quota_errors_are_classified_correctly(
    mock_provider,
    monkeypatch,
    error_code,
    expected_exception,
):
    provider, client = mock_provider
    provider_module = importlib.import_module(
        "app.embeddings.providers.openai"
    )

    class FakeRateLimitError(Exception):
        def __init__(self, code):
            super().__init__("Simulated OpenAI rate limit")
            self.code = code
            self.body = (
                {"error": {"code": code}}
                if code
                else {}
            )

    monkeypatch.setattr(
        provider_module,
        "RateLimitError",
        FakeRateLimitError,
    )

    client.embeddings.create.side_effect = FakeRateLimitError(
        error_code
    )

    with pytest.raises(expected_exception):
        await provider.embed(["Test document"])

@pytest.mark.anyio
async def test_embedding_provider_factory_creates_openai_provider(
    embedding_config: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.embeddings.factory as factory_module

    expected_provider = object()

    def fake_provider(*, config: Settings) -> object:
        assert config is embedding_config
        return expected_provider

    monkeypatch.setattr(
        factory_module,
        "OpenAIEmbeddingProvider",
        fake_provider,
    )

    result = factory_module.create_embedding_provider(
        config=embedding_config
    )

    assert result is expected_provider
