
from typing import Protocol

from app.llm.schemas import LLMRequest, LLMResponse


class LLMProvider(Protocol):
    """Contract implemented by every LLM provider."""

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a response from the supplied conversation context."""

    async def close(self) -> None:
        """Release provider resources."""
