from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import Settings
from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
    EmbeddingConnectionError,
    EmbeddingInputError,
    EmbeddingQuotaExceededError,
    EmbeddingRateLimitError,
    EmbeddingResponseError,
    EmbeddingTimeoutError,
)
from app.embeddings.providers.gemini import GeminiEmbeddingProvider


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def config():
    return Settings(
        _env_file=None,
        gemini_api_key="test-gemini-key",
        gemini_embedding_model="gemini-embedding-001",
        embedding_dimensions=3,
        embedding_batch_size=2,
    )


@pytest.fixture
def provider_setup(monkeypatch, config):
    client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                embed_content=AsyncMock(),
            ),
            aclose=AsyncMock(),
        )
    )

    monkeypatch.setattr(
        "app.embeddings.providers.gemini.genai.Client",
        lambda **kwargs: client,
    )

    provider = GeminiEmbeddingProvider(config)

    return provider, client


def make_response(vectors):
    return SimpleNamespace(
        embeddings=[SimpleNamespace(values=vector) for vector in vectors]
    )


@pytest.mark.anyio
async def test_gemini_embedding_success(provider_setup):
    provider, client = provider_setup

    client.aio.models.embed_content.return_value = make_response(
        [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
        ]
    )

    result = await provider.embed(["First document", "Second document"])

    assert result.provider if hasattr(result, "provider") else True
    assert result.model == "gemini-embedding-001"
    assert result.dimensions == 3
    assert len(result.embeddings) == 2
    assert result.total_tokens == 0

    client.aio.models.embed_content.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("transport_error", "expected_exception"),
    [
        (
            httpx.ReadTimeout("Simulated HTTPX timeout"),
            EmbeddingTimeoutError,
        ),
        (
            httpx.ConnectError(
                "Simulated HTTPX connection failure",
                request=httpx.Request(
                    "POST",
                    "https://generativelanguage.googleapis.com",
                ),
            ),
            EmbeddingConnectionError,
        ),
    ],
)
async def test_gemini_embedding_maps_httpx_transport_errors(
    provider_setup,
    transport_error,
    expected_exception,
):
    provider, client = provider_setup
    client.aio.models.embed_content.side_effect = transport_error

    with pytest.raises(expected_exception) as exc_info:
        await provider.embed(["Test document"])

    assert exc_info.value.__cause__ is transport_error


@pytest.mark.anyio
async def test_gemini_embedding_batches_inputs(provider_setup):
    provider, client = provider_setup

    client.aio.models.embed_content.side_effect = [
        make_response([[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]),
        make_response([[0.7, 0.8, 0.9]]),
    ]

    result = await provider.embed(["First", "Second", "Third"])

    assert len(result.embeddings) == 3
    assert client.aio.models.embed_content.await_count == 2

    first_call = client.aio.models.embed_content.await_args_list[0]
    second_call = client.aio.models.embed_content.await_args_list[1]

    assert first_call.kwargs["contents"] == ["First", "Second"]
    assert second_call.kwargs["contents"] == ["Third"]


@pytest.mark.anyio
async def test_gemini_embedding_uses_configured_dimensions(provider_setup):
    provider, client = provider_setup

    client.aio.models.embed_content.return_value = make_response([[0.1, 0.2, 0.3]])

    await provider.embed(["Test document"])

    arguments = client.aio.models.embed_content.await_args.kwargs

    assert arguments["config"]["output_dimensionality"] == 3


@pytest.mark.anyio
async def test_gemini_embedding_rejects_empty_input(provider_setup):
    provider, client = provider_setup

    with pytest.raises(EmbeddingInputError):
        await provider.embed([])

    client.aio.models.embed_content.assert_not_awaited()


@pytest.mark.anyio
async def test_gemini_embedding_rejects_blank_input(provider_setup):
    provider, client = provider_setup

    with pytest.raises(EmbeddingInputError):
        await provider.embed(["Valid", "  "])

    client.aio.models.embed_content.assert_not_awaited()


@pytest.mark.anyio
async def test_gemini_embedding_rejects_wrong_dimensions(provider_setup):
    provider, client = provider_setup

    client.aio.models.embed_content.return_value = make_response([[0.1, 0.2]])

    with pytest.raises(EmbeddingResponseError):
        await provider.embed(["Test document"])


@pytest.mark.anyio
async def test_gemini_embedding_rejects_non_finite_values(provider_setup):
    provider, client = provider_setup

    client.aio.models.embed_content.return_value = make_response(
        [[0.1, float("nan"), 0.3]]
    )

    with pytest.raises(EmbeddingResponseError):
        await provider.embed(["Test document"])


def test_gemini_provider_rejects_missing_api_key():
    config = Settings(
        _env_file=None,
        gemini_api_key="",
    )

    with pytest.raises(EmbeddingAuthenticationError):
        GeminiEmbeddingProvider(config)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error_message", "expected_exception"),
    [
        (
            "Resource exhausted: quota exceeded",
            EmbeddingQuotaExceededError,
        ),
        (
            "Free tier limit: 0",
            EmbeddingQuotaExceededError,
        ),
        (
            "Too many requests",
            EmbeddingRateLimitError,
        ),
    ],
)
async def test_gemini_quota_errors_are_classified_correctly(
    provider_setup,
    monkeypatch,
    error_message,
    expected_exception,
):
    provider, client = provider_setup

    import importlib

    provider_module = importlib.import_module("app.embeddings.providers.gemini")

    class FakeAPIError(Exception):
        def __init__(self, code, message):
            super().__init__(message)
            self.code = code

    monkeypatch.setattr(
        provider_module,
        "errors",
        SimpleNamespace(APIError=FakeAPIError),
    )

    client.aio.models.embed_content.side_effect = FakeAPIError(
        429,
        error_message,
    )

    with pytest.raises(expected_exception):
        await provider.embed(["Test document"])


@pytest.mark.anyio
async def test_gemini_provider_closes_client(provider_setup):
    provider, client = provider_setup

    await provider.close()

    client.aio.aclose.assert_awaited_once()
