
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.embeddings.exceptions import (
    EmbeddingInputError,
    EmbeddingResponseError,
)
from app.embeddings.providers.openai import OpenAIEmbeddingProvider


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio for AnyIO-based asynchronous tests."""

    return "asyncio"


@pytest.fixture
def embedding_config() -> Settings:
    """Provide isolated embedding configuration for tests."""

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
    """Create a provider with a mocked OpenAI client."""

    client = SimpleNamespace(
        embeddings=SimpleNamespace(
            create=AsyncMock(),
        ),
        close=AsyncMock(),
    )

    monkeypatch.setattr(
        "app.embeddings.providers.openai.AsyncOpenAI",
        lambda **kwargs: client,
    )

    provider = OpenAIEmbeddingProvider(config=embedding_config)

    return provider, client


def make_embedding_response(
    vectors: list[tuple[int, list[float]]],
    *,
    model: str = "test-embedding-model",
    total_tokens: int = 10,
) -> SimpleNamespace:
    """Build a mock response matching the OpenAI SDK structure."""

    return SimpleNamespace(
        data=[
            SimpleNamespace(
                index=index,
                embedding=vector,
            )
            for index, vector in vectors
        ],
        model=model,
        usage=SimpleNamespace(
            total_tokens=total_tokens,
        ),
    )


@pytest.mark.anyio
async def test_embed_single_batch(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Generate embeddings for a single batch."""

    provider, client = mock_provider

    client.embeddings.create.return_value = make_embedding_response(
        [
            (0, [0.1, 0.2, 0.3]),
            (1, [0.4, 0.5, 0.6]),
        ],
        total_tokens=15,
    )

    result = await provider.embed(
        ["First document", "Second document"]
    )

    assert len(result.embeddings) == 2
    assert result.embeddings == (
        (0.1, 0.2, 0.3),
        (0.4, 0.5, 0.6),
    )
    assert result.model == "test-embedding-model"
    assert result.dimensions == 3
    assert result.total_tokens == 15

    client.embeddings.create.assert_awaited_once_with(
        model="test-embedding-model",
        input=["First document", "Second document"],
        dimensions=3,
    )


@pytest.mark.anyio
async def test_embed_multiple_batches_preserves_order(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Batching must preserve original input ordering."""

    provider, client = mock_provider

    client.embeddings.create.side_effect = [
        make_embedding_response(
            [
                (1, [2.0, 2.0, 2.0]),
                (0, [1.0, 1.0, 1.0]),
            ],
            total_tokens=12,
        ),
        make_embedding_response(
            [
                (0, [3.0, 3.0, 3.0]),
            ],
            total_tokens=6,
        ),
    ]

    result = await provider.embed(
        [
            "First document",
            "Second document",
            "Third document",
        ]
    )

    assert result.embeddings == (
        (1.0, 1.0, 1.0),
        (2.0, 2.0, 2.0),
        (3.0, 3.0, 3.0),
    )

    assert result.total_tokens == 18
    assert result.dimensions == 3
    assert client.embeddings.create.await_count == 2

    calls = client.embeddings.create.await_args_list

    assert calls[0].kwargs["input"] == [
        "First document",
        "Second document",
    ]

    assert calls[1].kwargs["input"] == [
        "Third document",
    ]


@pytest.mark.anyio
async def test_embed_rejects_empty_input(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Empty input must be rejected."""

    provider, client = mock_provider

    with pytest.raises(EmbeddingInputError):
        await provider.embed([])

    client.embeddings.create.assert_not_awaited()


@pytest.mark.anyio
async def test_embed_rejects_string_instead_of_sequence(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """A single string must not be treated as a sequence of texts."""

    provider, client = mock_provider

    with pytest.raises(EmbeddingInputError):
        await provider.embed("This is not a valid batch")

    client.embeddings.create.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "invalid_text",
    [
        "",
        "   ",
        None,
        123,
    ],
)
async def test_embed_rejects_invalid_text(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
    invalid_text: object,
) -> None:
    """Invalid text values must be rejected before API calls."""

    provider, client = mock_provider

    with pytest.raises(EmbeddingInputError):
        await provider.embed([invalid_text])  # type: ignore[list-item]

    client.embeddings.create.assert_not_awaited()


@pytest.mark.anyio
async def test_embed_rejects_wrong_vector_dimensions(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Returned vectors must match configured dimensions."""

    provider, client = mock_provider

    client.embeddings.create.return_value = make_embedding_response(
        [(0, [0.1, 0.2])]
    )

    with pytest.raises(EmbeddingResponseError):
        await provider.embed(["Test document"])


@pytest.mark.anyio
async def test_embed_rejects_missing_embedding(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Every input must have a corresponding embedding."""

    provider, client = mock_provider

    client.embeddings.create.return_value = make_embedding_response(
        [(0, [0.1, 0.2, 0.3])]
    )

    with pytest.raises(EmbeddingResponseError):
        await provider.embed(
            ["First document", "Second document"]
        )


@pytest.mark.anyio
async def test_embed_rejects_duplicate_response_indexes(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Duplicate response indexes must be rejected."""

    provider, client = mock_provider

    client.embeddings.create.return_value = make_embedding_response(
        [
            (0, [0.1, 0.2, 0.3]),
            (0, [0.4, 0.5, 0.6]),
        ]
    )

    with pytest.raises(EmbeddingResponseError):
        await provider.embed(
            ["First document", "Second document"]
        )


@pytest.mark.anyio
async def test_close_releases_openai_client(
    mock_provider: tuple[
        OpenAIEmbeddingProvider,
        SimpleNamespace,
    ],
) -> None:
    """Closing the provider must close the underlying client."""

    provider, client = mock_provider

    await provider.close()

    client.close.assert_awaited_once()
