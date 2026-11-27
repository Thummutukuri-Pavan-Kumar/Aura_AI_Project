
from collections.abc import Sequence
from typing import Protocol

from app.embeddings.schemas import EmbeddingResponse


class EmbeddingProvider(Protocol):
    """Contract implemented by every embedding provider."""

    async def embed(
        self,
        texts: Sequence[str],
    ) -> EmbeddingResponse:
        """Generate embeddings for the supplied texts."""

    async def close(self) -> None:
        """Release provider resources."""
