
import logging
from collections.abc import Sequence
from functools import lru_cache
from math import floor

import tiktoken
from tiktoken import Encoding

from app.llm.schemas import LLMMessage

logger = logging.getLogger(__name__)

MESSAGE_OVERHEAD_TOKENS = 4
REQUEST_OVERHEAD_TOKENS = 2


class ContextWindowExceededError(Exception):
    """Raised when the current message cannot fit the input budget."""


@lru_cache(maxsize=8)
def _get_encoding(encoding_name: str) -> Encoding:
    """Load and cache a tokenizer encoding."""

    try:
        return tiktoken.get_encoding(encoding_name)
    except ValueError as exc:
        raise ValueError(
            f"Unsupported tokenizer encoding: {encoding_name}"
        ) from exc


def estimate_text_tokens(
    text: str,
    *,
    encoding_name: str,
) -> int:
    """Estimate the number of tokens in a text string."""

    encoding = _get_encoding(encoding_name)

    return len(
        encoding.encode(
            text,
            disallowed_special=(),
        )
    )


def estimate_message_tokens(
    message: LLMMessage,
    *,
    encoding_name: str,
) -> int:
    """Estimate tokens for one message, including formatting overhead."""

    role_tokens = estimate_text_tokens(
        message.role,
        encoding_name=encoding_name,
    )

    content_tokens = estimate_text_tokens(
        message.content,
        encoding_name=encoding_name,
    )

    return (
        MESSAGE_OVERHEAD_TOKENS
        + role_tokens
        + content_tokens
    )


def estimate_request_tokens(
    messages: Sequence[LLMMessage],
    *,
    instructions: str | None,
    encoding_name: str,
) -> int:
    """Estimate total input tokens for instructions and messages."""

    total = REQUEST_OVERHEAD_TOKENS

    if instructions:
        total += estimate_text_tokens(
            instructions,
            encoding_name=encoding_name,
        )
        total += MESSAGE_OVERHEAD_TOKENS

    total += sum(
        estimate_message_tokens(
            message,
            encoding_name=encoding_name,
        )
        for message in messages
    )

    return total


def _group_conversation_turns(
    messages: Sequence[LLMMessage],
) -> list[list[LLMMessage]]:
    """Group each user message with its following assistant responses.

    An unanswered user message is retained as an independent group.
    This supports conversations where an earlier provider request failed.
    """

    groups: list[list[LLMMessage]] = []
    current_group: list[LLMMessage] = []

    for message in messages:
        if message.role == "user":
            if current_group:
                groups.append(current_group)

            current_group = [message]

        elif message.role == "assistant":
            if current_group:
                current_group.append(message)
            else:
                # This can occur when the fetched history starts partway
                # through an older conversation.
                groups.append([message])

        else:
            raise ValueError(
                "Conversation context supports only user and assistant "
                "messages."
            )

    if current_group:
        groups.append(current_group)

    return groups


def build_bounded_context(
    messages: Sequence[LLMMessage],
    *,
    instructions: str | None,
    max_input_tokens: int,
    safety_margin: float,
    encoding_name: str,
) -> list[LLMMessage]:
    """Select the newest complete conversation groups within the budget.

    The final user message is mandatory. Older conversation groups are
    discarded first when the estimated request exceeds the budget.

    The safety margin reduces the usable budget to account for estimation
    differences and provider-side request formatting.
    """

    if not messages:
        raise ValueError("At least one conversation message is required.")

    if messages[-1].role != "user":
        raise ValueError(
            "The latest conversation message must be a user message."
        )

    if max_input_tokens <= 0:
        raise ValueError("Input token budget must be positive.")

    if not 0 <= safety_margin < 1:
        raise ValueError("Safety margin must be between 0 and 1.")

    effective_budget = floor(
        max_input_tokens * (1 - safety_margin)
    )

    groups = _group_conversation_turns(messages)

    if not groups or not groups[-1]:
        raise ValueError("The latest user message is missing.")

    latest_group = groups[-1]

    latest_tokens = estimate_request_tokens(
        latest_group,
        instructions=instructions,
        encoding_name=encoding_name,
    )

    if latest_tokens > effective_budget:
        logger.warning(
            "Current message exceeds input budget: "
            "estimated_tokens=%s effective_budget=%s",
            latest_tokens,
            effective_budget,
        )

        raise ContextWindowExceededError(
            "Your message is too large to process within the configured "
            "AI input limit. Please shorten your message and retry."
        )

    selected_groups = list(latest_group)

    # Add older groups from newest to oldest. Stop at the first group
    # that does not fit so the selected history remains a chronological
    # suffix rather than containing arbitrary gaps.
    for previous_group in reversed(groups[:-1]):
        candidate = previous_group + selected_groups

        candidate_tokens = estimate_request_tokens(
            candidate,
            instructions=instructions,
            encoding_name=encoding_name,
        )

        if candidate_tokens > effective_budget:
            break

        selected_groups = candidate

    logger.debug(
        "Conversation context selected: messages=%s estimated_tokens=%s "
        "effective_budget=%s",
        len(selected_groups),
        estimate_request_tokens(
            selected_groups,
            instructions=instructions,
            encoding_name=encoding_name,
        ),
        effective_budget,
    )

    return selected_groups
