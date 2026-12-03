
import logging
import math
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.exceptions import EmbeddingResponseError
from app.modules.documents.models import Document, DocumentChunk
from app.modules.retrieval.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


def retrieve_relevant_chunks(
    db: Session,
    *,
    workspace_id: UUID,
    query_embedding: Sequence[float],
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """Retrieve relevant completed document chunks for one workspace."""

    if len(query_embedding) != settings.embedding_dimensions:
        raise EmbeddingResponseError(
            "Query embedding has unexpected dimensions."
        )

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in query_embedding
    ):
        raise EmbeddingResponseError(
            "Query embedding contains invalid values."
        )

    result_limit = (
        top_k if top_k is not None else settings.retrieval_top_k
    )

    if not 1 <= result_limit <= 50:
        raise ValueError("Retrieval limit must be between 1 and 50.")

    distance = DocumentChunk.embedding.cosine_distance(
        list(query_embedding)
    )

    max_distance = 1.0 - settings.retrieval_min_similarity

    statement = (
        select(
            DocumentChunk,
            Document.original_filename,
            distance.label("distance"),
        )
        .join(
            Document,
            (Document.id == DocumentChunk.document_id)
            & (Document.workspace_id == DocumentChunk.workspace_id),
        )
        .where(
            DocumentChunk.workspace_id == workspace_id,
            Document.status == "completed",
            DocumentChunk.embedding.is_not(None),
            distance <= max_distance,
        )
        .order_by(distance.asc())
        .limit(result_limit)
    )

    rows = db.execute(statement).all()

    results = [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            content=chunk.content,
            chunk_index=chunk.chunk_index,
            token_count=chunk.token_count,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            similarity=1.0 - float(chunk_distance),
        )
        for chunk, filename, chunk_distance in rows
    ]

    logger.info(
        "Document retrieval completed: workspace_id=%s results=%s",
        workspace_id,
        len(results),
    )

    return results
