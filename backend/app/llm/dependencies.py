
from fastapi import HTTPException, Request, status

from app.llm.base import LLMProvider


def get_llm_provider(request: Request) -> LLMProvider:
    """Return the application-scoped LLM provider."""

    provider = getattr(request.app.state, "llm_provider", None)

    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is not configured.",
        )

    return provider
