
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EmbeddingResponse:
    """Structured response containing generated text embeddings."""

    embeddings: tuple[tuple[float, ...], ...]
    model: str
    dimensions: int
    total_tokens: int
