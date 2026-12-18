import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

import app.llm.providers.gemini as gemini_module
from app.core.config import Settings
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMEmptyResponseError,
    LLMProviderError,
    LLMProviderRequestError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.providers.gemini import GeminiProvider
from app.llm.schemas import LLMMessage, LLMRequest


class FakeGeminiClient:
    """Mock asynchronous Gemini SDK client."""

    def __init__(self, **kwargs) -> None:
        self.config = kwargs

        self.models = SimpleNamespace(
            generate_content=AsyncMock(),
        )

        self.aio = SimpleNamespace(
            models=self.models,
            aclose=AsyncMock(),
        )


@pytest.fixture
def provider_setup(monkeypatch):
    """Create a Gemini provider with a mocked SDK client."""

    clients = []

    def create_client(**kwargs):
        client = FakeGeminiClient(**kwargs)
        clients.append(client)
        return client

    monkeypatch.setattr(
        gemini_module.genai,
        "Client",
        create_client,
    )

    config = Settings(
        _env_file=None,
        gemini_api_key="test-gemini-api-key",
        gemini_llm_model="gemini-2.5-flash-lite",
        llm_timeout_seconds=30,
        llm_max_output_tokens=512,
    )

    provider = GeminiProvider(config)

    return provider, clients[0]


def make_response(
    *,
    content="Hello from Gemini.",
    model="gemini-2.5-flash-lite",
):
    """Build a mock Gemini generation response."""

    return SimpleNamespace(
        text=content,
        model_version=model,
        response_id="gemini-response-123",
        usage_metadata=SimpleNamespace(
            prompt_token_count=15,
            candidates_token_count=25,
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


def test_gemini_provider_initializes_client(provider_setup):
    provider, client = provider_setup

    assert isinstance(provider, GeminiProvider)
    assert client.config["api_key"] == "test-gemini-api-key"
    assert client.config["http_options"].timeout == 30000


def test_gemini_provider_generates_response(provider_setup):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response()

    response = asyncio.run(provider.generate(make_request()))

    assert response.content == "Hello from Gemini."
    assert response.provider == "gemini"
    assert response.model == "gemini-2.5-flash-lite"
    assert response.response_id == "gemini-response-123"
    assert response.input_tokens == 15
    assert response.output_tokens == 25

    client.models.generate_content.assert_awaited_once()


def test_gemini_provider_uses_configured_output_limit(
    provider_setup,
):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response()

    asyncio.run(provider.generate(make_request()))

    arguments = client.models.generate_content.await_args.kwargs

    assert arguments["config"]["max_output_tokens"] == 512
    assert arguments["model"] == "gemini-2.5-flash-lite"


def test_gemini_provider_uses_request_output_limit(
    provider_setup,
):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response()

    request = LLMRequest(
        messages=[LLMMessage(role="user", content="Hello")],
        max_output_tokens=256,
    )

    asyncio.run(provider.generate(request))

    arguments = client.models.generate_content.await_args.kwargs

    assert arguments["config"]["max_output_tokens"] == 256


def test_gemini_provider_combines_system_instructions(
    provider_setup,
):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response()

    request = LLMRequest(
        instructions="You are AURA AI.",
        messages=[
            LLMMessage(
                role="system",
                content="Be accurate.",
            ),
            LLMMessage(
                role="developer",
                content="Be concise.",
            ),
            LLMMessage(
                role="user",
                content="Explain RAG.",
            ),
        ],
    )

    asyncio.run(provider.generate(request))

    arguments = client.models.generate_content.await_args.kwargs

    assert arguments["config"]["system_instruction"] == (
        "You are AURA AI.\n\nBe accurate.\n\nBe concise."
    )

    assert arguments["contents"] == [
        {
            "role": "user",
            "parts": [{"text": "Explain RAG."}],
        }
    ]


def test_gemini_provider_converts_assistant_messages(
    provider_setup,
):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response()

    request = LLMRequest(
        messages=[
            LLMMessage(role="user", content="Hello"),
            LLMMessage(role="assistant", content="Welcome"),
            LLMMessage(role="user", content="Continue"),
        ]
    )

    asyncio.run(provider.generate(request))

    arguments = client.models.generate_content.await_args.kwargs

    assert arguments["contents"] == [
        {
            "role": "user",
            "parts": [{"text": "Hello"}],
        },
        {
            "role": "model",
            "parts": [{"text": "Welcome"}],
        },
        {
            "role": "user",
            "parts": [{"text": "Continue"}],
        },
    ]


def test_gemini_provider_rejects_empty_request(provider_setup):
    provider, client = provider_setup

    request = LLMRequest(
        messages=[
            LLMMessage(
                role="system",
                content="Only instructions.",
            )
        ]
    )

    with pytest.raises(LLMProviderRequestError):
        asyncio.run(provider.generate(request))

    client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "content",
    ["", "   "],
)
def test_gemini_provider_rejects_empty_response(
    provider_setup,
    content,
):
    provider, client = provider_setup

    client.models.generate_content.return_value = make_response(content=content)

    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(provider.generate(make_request()))


def test_gemini_provider_handles_blocked_response(provider_setup):
    provider, client = provider_setup

    class BlockedResponse:
        @property
        def text(self):
            raise ValueError("Response blocked by safety filters.")

    client.models.generate_content.return_value = BlockedResponse()

    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(provider.generate(make_request()))


@pytest.mark.parametrize(
    ("status_code", "message", "details", "expected_exception"),
    [
        (
            401,
            "Invalid API key",
            None,
            LLMAuthenticationError,
        ),
        (
            403,
            "Permission denied",
            None,
            LLMAuthenticationError,
        ),
        (
            429,
            "Resource exhausted. Retry later.",
            None,
            LLMRateLimitError,
        ),
        (
            429,
            "You exceeded your current quota. Check your plan and billing.",
            None,
            LLMQuotaExceededError,
        ),
        (
            429,
            "Resource exhausted",
            {
                "error": {
                    "details": [
                        {
                            "reason": "insufficient_quota",
                        }
                    ]
                }
            },
            LLMQuotaExceededError,
        ),
        (
            408,
            "Request timeout",
            None,
            LLMTimeoutError,
        ),
        (
            400,
            "Invalid request",
            None,
            LLMProviderRequestError,
        ),
        (
            500,
            "Internal server error",
            None,
            LLMProviderError,
        ),
    ],
)
def test_gemini_provider_maps_api_errors(
    status_code,
    message,
    details,
    expected_exception,
):
    exception = SimpleNamespace(
        code=status_code,
        message=message,
        details=details,
        status="RESOURCE_EXHAUSTED" if status_code == 429 else "",
    )

    mapped_exception = GeminiProvider._map_api_error(exception)

    assert isinstance(mapped_exception, expected_exception)


def test_gemini_provider_maps_timeout(provider_setup):
    provider, client = provider_setup

    client.models.generate_content.side_effect = TimeoutError("Simulated timeout")

    with pytest.raises(LLMTimeoutError):
        asyncio.run(provider.generate(make_request()))


@pytest.mark.parametrize(
    ("transport_error", "expected_exception"),
    [
        (
            httpx.ReadTimeout("Simulated HTTPX timeout"),
            LLMTimeoutError,
        ),
        (
            httpx.ConnectError(
                "Simulated HTTPX connection failure",
                request=httpx.Request(
                    "POST",
                    "https://generativelanguage.googleapis.com",
                ),
            ),
            LLMConnectionError,
        ),
    ],
)
def test_gemini_provider_maps_httpx_transport_errors(
    provider_setup,
    transport_error,
    expected_exception,
):
    provider, client = provider_setup
    client.models.generate_content.side_effect = transport_error

    with pytest.raises(expected_exception) as exc_info:
        asyncio.run(provider.generate(make_request()))

    assert exc_info.value.__cause__ is transport_error


def test_gemini_provider_maps_connection_failure(provider_setup):
    provider, client = provider_setup

    fake_exception = type(
        "FakeConnectionError",
        (Exception,),
        {},
    )

    client.models.generate_content.side_effect = fake_exception(
        "Simulated connection failure"
    )

    with pytest.raises(LLMConnectionError):
        asyncio.run(provider.generate(make_request()))


def test_gemini_provider_maps_unexpected_failure(provider_setup):
    provider, client = provider_setup

    client.models.generate_content.side_effect = RuntimeError("Unexpected SDK failure")

    with pytest.raises(LLMProviderError):
        asyncio.run(provider.generate(make_request()))


def test_gemini_provider_closes_client(provider_setup):
    provider, client = provider_setup

    asyncio.run(provider.close())

    client.aio.aclose.assert_awaited_once()
