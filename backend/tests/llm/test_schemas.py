
import pytest
from pydantic import ValidationError

from app.llm.schemas import LLMMessage, LLMRequest, LLMResponse


def test_llm_message_accepts_valid_content() -> None:
    message = LLMMessage(
        role="user",
        content="  Hello AURA  ",
    )

    assert message.role == "user"
    assert message.content == "Hello AURA"


def test_llm_message_rejects_blank_content() -> None:
    with pytest.raises(ValidationError):
        LLMMessage(role="user", content="   ")


def test_llm_message_rejects_invalid_role() -> None:
    with pytest.raises(ValidationError):
        LLMMessage(role="invalid", content="Hello")


def test_llm_request_requires_at_least_one_message() -> None:
    with pytest.raises(ValidationError):
        LLMRequest(messages=[])


def test_llm_request_rejects_zero_output_tokens() -> None:
    with pytest.raises(ValidationError):
        LLMRequest(
            messages=[LLMMessage(role="user", content="Hello")],
            max_output_tokens=0,
        )


def test_llm_response_accepts_valid_response() -> None:
    response = LLMResponse(
        content="Hello from AURA.",
        provider="openai",
        model="gpt-6.2-sol",
        response_id="resp_test123",
        input_tokens=10,
        output_tokens=20,
    )

    assert response.content == "Hello from AURA."
    assert response.provider == "openai"
    assert response.input_tokens == 10
    assert response.output_tokens == 20


def test_llm_response_rejects_negative_token_usage() -> None:
    with pytest.raises(ValidationError):
        LLMResponse(
            content="Hello",
            provider="openai",
            model="gpt-6.2-sol",
            response_id="resp_test123",
            input_tokens=-1,
        )
