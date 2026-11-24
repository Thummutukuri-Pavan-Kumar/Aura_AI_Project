import pytest

from app.llm.context import (
    ContextWindowExceededError,
    build_bounded_context,
    estimate_message_tokens,
    estimate_request_tokens,
)
from app.llm.schemas import LLMMessage

ENCODING = "o200k_base"


def make_message(role: str, content: str) -> LLMMessage:
    return LLMMessage(role=role, content=content)


def build_context(
    messages: list[LLMMessage],
    *,
    max_input_tokens: int = 12_000,
    instructions: str | None = None,
    safety_margin: float = 0,
) -> list[LLMMessage]:
    return build_bounded_context(
        messages,
        instructions=instructions,
        max_input_tokens=max_input_tokens,
        safety_margin=safety_margin,
        encoding_name=ENCODING,
    )


def test_estimate_message_tokens_returns_positive_count() -> None:
    message = make_message("user", "Hello, AURA AI!")

    token_count = estimate_message_tokens(
        message,
        encoding_name=ENCODING,
    )

    assert token_count > 0


def test_instructions_increase_estimated_request_tokens() -> None:
    messages = [make_message("user", "Hello")]

    without_instructions = estimate_request_tokens(
        messages,
        instructions=None,
        encoding_name=ENCODING,
    )
    with_instructions = estimate_request_tokens(
        messages,
        instructions="You are a helpful assistant.",
        encoding_name=ENCODING,
    )

    assert with_instructions > without_instructions


def test_context_preserves_all_messages_when_budget_allows() -> None:
    messages = [
        make_message("user", "What is Python?"),
        make_message("assistant", "Python is a programming language."),
        make_message("user", "What is FastAPI?"),
    ]

    result = build_context(messages)

    assert result == messages


def test_context_drops_oldest_turns_first() -> None:
    messages = [
        make_message("user", "Old question " * 500),
        make_message("assistant", "Old answer " * 500),
        make_message("user", "Recent question"),
        make_message("assistant", "Recent answer"),
        make_message("user", "Current question"),
    ]

    recent_messages = messages[2:]
    required_tokens = estimate_request_tokens(
        recent_messages,
        instructions=None,
        encoding_name=ENCODING,
    )

    result = build_context(
        messages,
        max_input_tokens=required_tokens,
    )

    assert result == recent_messages


def test_context_preserves_current_unanswered_user_message() -> None:
    messages = [
        make_message("user", "Previous question"),
        make_message("assistant", "Previous answer"),
        make_message("user", "Current unanswered question"),
    ]

    result = build_context(messages)

    assert result[-1] == messages[-1]


def test_context_drops_old_unanswered_message_when_needed() -> None:
    messages = [
        make_message("user", "Old unanswered question " * 500),
        make_message("user", "Recent question"),
        make_message("assistant", "Recent answer"),
        make_message("user", "Current question"),
    ]

    recent_messages = messages[1:]
    required_tokens = estimate_request_tokens(
        recent_messages,
        instructions=None,
        encoding_name=ENCODING,
    )

    result = build_context(
        messages,
        max_input_tokens=required_tokens,
    )

    assert result == recent_messages


def test_context_rejects_oversized_current_message() -> None:
    messages = [
        make_message("user", "AURA " * 10_000),
    ]

    with pytest.raises(ContextWindowExceededError):
        build_context(
            messages,
            max_input_tokens=100,
        )


def test_context_rejects_empty_messages() -> None:
    with pytest.raises(ValueError):
        build_context([])


def test_context_requires_latest_message_to_be_from_user() -> None:
    messages = [
        make_message("user", "Hello"),
        make_message("assistant", "Hi"),
    ]

    with pytest.raises(ValueError):
        build_context(messages)


@pytest.mark.parametrize(
    ("max_input_tokens", "safety_margin"),
    [
        (0, 0),
        (100, -0.1),
        (100, 1),
    ],
)
def test_context_rejects_invalid_configuration(
    max_input_tokens: int,
    safety_margin: float,
) -> None:
    messages = [make_message("user", "Hello")]

    with pytest.raises(ValueError):
        build_context(
            messages,
            max_input_tokens=max_input_tokens,
            safety_margin=safety_margin,
        )