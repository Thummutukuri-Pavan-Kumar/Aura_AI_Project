
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import app.llm.providers.openai as openai_module
from app.core.config import Settings
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMEmptyResponseError,
    LLMProviderError,
    LLMProviderRequestError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.providers.openai import OpenAIProvider
from app.llm.schemas import LLMMessage, LLMRequest


class FakeOpenAIClient:
    """Mock asynchronous OpenAI SDK client."""

    def __init__(self, **kwargs) -> None:
        self.config = kwargs
        self.responses = SimpleNamespace(
            create=AsyncMock(),
        )
        self.close = AsyncMock()


@pytest.fixture
def provider_setup(monkeypatch):
    """Create an OpenAI provider with a mocked SDK client."""

    clients = []

    def create_client(**kwargs):
        client = FakeOpenAIClient(**kwargs)
        clients.append(client)
        return client

    monkeypatch.setattr(
        openai_module,
        "AsyncOpenAI",
        create_client,
    )

    config = Settings(
        _env_file=None,
        openai_api_key="test-api-key",
        openai_model="gpt-6.2-sol",
        llm_timeout_seconds=30,
        llm_max_output_tokens=512,
    )

    provider = OpenAIProvider(config)

    return provider, clients[0]


def make_response(
    *,
    content="Hello from AURA.",
    model="gpt-6.2-sol",
):
    """Build a mock Responses API result."""

    return SimpleNamespace(
        output_text=content,
        id="resp_test123",
        model=model,
        usage=SimpleNamespace(
            input_tokens=15,
            output_tokens=25,
        ),
    )


def make_request() -> LLMRequest:
    return LLMRequest(
        messages=[
            LLMMessage(
                role="user",
                content="Hello AURA",
            )
        ]
    )


def test_openai_provider_initializes_client(provider_setup) -> None:
    provider, client = provider_setup

    assert isinstance(provider, OpenAIProvider)
    assert client.config["timeout"] == 30
    assert client.config["max_retries"] == 2


def test_openai_provider_generates_response(provider_setup) -> None:
    provider, client = provider_setup
    client.responses.create.return_value = make_response()

    response = asyncio.run(
        provider.generate(make_request())
    )

    assert response.content == "Hello from AURA."
    assert response.provider == "openai"
    assert response.model == "gpt-6.2-sol"
    assert response.response_id == "resp_test123"
    assert response.input_tokens == 15
    assert response.output_tokens == 25

    client.responses.create.assert_awaited_once()


def test_openai_provider_uses_configured_output_limit(
    provider_setup,
) -> None:
    provider, client = provider_setup
    client.responses.create.return_value = make_response()

    asyncio.run(provider.generate(make_request()))

    arguments = client.responses.create.await_args.kwargs

    assert arguments["max_output_tokens"] == 512
    assert arguments["model"] == "gpt-6.2-sol"


def test_openai_provider_uses_request_output_limit(
    provider_setup,
) -> None:
    provider, client = provider_setup
    client.responses.create.return_value = make_response()

    request = LLMRequest(
        messages=[
            LLMMessage(role="user", content="Hello")
        ],
        max_output_tokens=256,
    )

    asyncio.run(provider.generate(request))

    arguments = client.responses.create.await_args.kwargs

    assert arguments["max_output_tokens"] == 256


def test_openai_provider_passes_instructions(provider_setup) -> None:
    provider, client = provider_setup
    client.responses.create.return_value = make_response()

    request = LLMRequest(
        messages=[
            LLMMessage(role="user", content="Hello")
        ],
        instructions="You are AURA AI.",
    )

    asyncio.run(provider.generate(request))

    arguments = client.responses.create.await_args.kwargs

    assert arguments["instructions"] == "You are AURA AI."


def test_openai_provider_rejects_empty_response(provider_setup) -> None:
    provider, client = provider_setup
    client.responses.create.return_value = make_response(
        content="   "
    )

    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(provider.generate(make_request()))


@pytest.mark.parametrize(
    ("exception_name", "application_exception"),
    [
        ("AuthenticationError", LLMAuthenticationError),
        ("RateLimitError", LLMRateLimitError),
        ("APITimeoutError", LLMTimeoutError),
        ("APIConnectionError", LLMConnectionError),
        ("BadRequestError", LLMProviderRequestError),
    ],
)
def test_openai_provider_maps_api_errors(
    provider_setup,
    monkeypatch,
    exception_name,
    application_exception,
) -> None:
    provider, client = provider_setup

    fake_exception = type(
        f"Fake{exception_name}",
        (Exception,),
        {},
    )

    monkeypatch.setattr(
        openai_module,
        exception_name,
        fake_exception,
    )

    client.responses.create.side_effect = fake_exception(
        "Simulated provider failure"
    )

    with pytest.raises(application_exception):
        asyncio.run(provider.generate(make_request()))


def test_openai_provider_maps_unexpected_api_status_error(
    provider_setup,
    monkeypatch,
) -> None:
    provider, client = provider_setup

    fake_exception = type(
        "FakeAPIStatusError",
        (Exception,),
        {"status_code": 500},
    )

    monkeypatch.setattr(
        openai_module,
        "APIStatusError",
        fake_exception,
    )

    client.responses.create.side_effect = fake_exception(
        "Simulated server error"
    )

    with pytest.raises(LLMProviderError):
        asyncio.run(provider.generate(make_request()))


def test_openai_provider_closes_client(provider_setup) -> None:
    provider, client = provider_setup

    asyncio.run(provider.close())

    client.close.assert_awaited_once()
