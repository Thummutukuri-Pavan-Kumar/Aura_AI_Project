
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Represent a relevant document chunk returned by retrieval."""

    chunk_id: UUID
    document_id: UUID
    filename: str
    content: str
    chunk_index: int
    token_count: int
    page_start: int | None
    page_end: int | None
    similarity: float
