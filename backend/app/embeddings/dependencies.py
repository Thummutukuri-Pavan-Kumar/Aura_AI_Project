
from fastapi import HTTPException, Request, status

from app.embeddings.base import EmbeddingProvider


def get_embedding_provider(request: Request) -> EmbeddingProvider:
    """Return the application-scoped embedding provider."""

    provider = getattr(
        request.app.state,
        "embedding_provider",
        None,
    )

    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The embedding service is not configured.",
        )

    return provider
