import logging
import math
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.embeddings import EmbeddingProvider, create_embedding_provider
from app.modules.documents.chunking import chunk_extracted_pdf
from app.modules.documents.extraction import extract_pdf_text
from app.modules.documents.models import (
    EMBEDDING_DIMENSIONS,
    Document,
    DocumentChunk,
)
from app.modules.documents.storage import get_stored_document_path

logger = logging.getLogger(__name__)

PROCESSING_LEASE_SECONDS = 1800


class DocumentProcessingError(Exception):
    """Raised when document processing fails."""


class DocumentNotFoundError(DocumentProcessingError):
    """Raised when the requested document does not exist."""


class DocumentAlreadyProcessingError(DocumentProcessingError):
    """Raised when another worker holds an active processing lease."""

    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: int,
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class DocumentNotReadyError(DocumentProcessingError):
    """Raised when a document is not eligible for processing."""


class DocumentLeaseLostError(DocumentProcessingError):
    """Raised when a worker no longer owns the processing lease."""


@dataclass(frozen=True, slots=True)
class DocumentProcessingResult:
    """Summary of a successfully processed document."""

    document_id: UUID
    status: str
    page_count: int
    chunk_count: int


def _claim_document(
    db: Session,
    document_id: UUID,
) -> tuple[Document, UUID | None]:
    """Claim a document or recover it when its processing lease expires."""

    document = db.execute(
        select(Document)
        .where(Document.id == document_id)
        .with_for_update()
    ).scalar_one_or_none()

    if document is None:
        raise DocumentNotFoundError("Document not found.")

    if document.status == "completed":
        return document, None

    database_now = db.scalar(select(func.now()))

    if document.status == "processing":
        lease_expiry = document.processing_lease_expires_at

        if lease_expiry is not None and lease_expiry > database_now:
            remaining_seconds = math.ceil(
                (lease_expiry - database_now).total_seconds()
            )

            raise DocumentAlreadyProcessingError(
                "Document is already being processed.",
                retry_after_seconds=max(1, remaining_seconds + 1),
            )

    elif document.status not in {"uploaded", "queued", "failed"}:
        raise DocumentNotReadyError(
            "Document is not eligible for processing."
        )

    processing_token = uuid4()

    document.status = "processing"
    document.error_message = None
    document.processing_token = processing_token
    document.processing_lease_expires_at = (
        database_now + timedelta(seconds=PROCESSING_LEASE_SECONDS)
    )

    db.commit()
    db.refresh(document)

    return document, processing_token


def _mark_document_failed(
    db: Session,
    document_id: UUID,
    processing_token: UUID,
    error: Exception,
) -> None:
    """Mark a document failed only when this worker still owns its lease."""

    try:
        db.rollback()

        document = db.execute(
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
        ).scalar_one_or_none()

        if document is None:
            return

        if (
            document.status != "processing"
            or document.processing_token != processing_token
        ):
            logger.warning(
                "Skipping failure update because processing ownership changed: "
                "document_id=%s",
                document_id,
            )
            return

        document.status = "failed"
        document.error_message = (
            f"Document processing failed ({type(error).__name__})."
        )
        document.processing_token = None
        document.processing_lease_expires_at = None

        db.commit()

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to update document processing status: document_id=%s",
            document_id,
        )


def _validate_embeddings(
    embeddings: tuple[tuple[float, ...], ...],
    *,
    expected_count: int,
    expected_dimensions: int,
) -> None:
    """Validate embedding count, dimensions and numeric values."""

    if len(embeddings) != expected_count:
        raise DocumentProcessingError(
            "Embedding count does not match the chunk count."
        )

    for index, embedding in enumerate(embeddings):
        if len(embedding) != expected_dimensions:
            raise DocumentProcessingError(
                f"Embedding {index} has an invalid dimension."
            )

        if not all(math.isfinite(value) for value in embedding):
            raise DocumentProcessingError(
                f"Embedding {index} contains invalid numeric values."
            )


async def process_document(
    db: Session,
    document_id: UUID,
    *,
    storage_dir: Path,
    embedding_provider: EmbeddingProvider | None = None,
) -> DocumentProcessingResult:
    """
    Extract, chunk, embed and persist an uploaded PDF.

    A lease and fencing token protect processing ownership.
    Database transactions are kept separate from external embedding calls.
    A caller-supplied embedding provider remains owned by the caller.
    """

    document, processing_token = _claim_document(db, document_id)

    if document.status == "completed":
        return DocumentProcessingResult(
            document_id=document.id,
            status=document.status,
            page_count=document.page_count or 0,
            chunk_count=document.chunk_count,
        )

    if processing_token is None:
        raise DocumentLeaseLostError(
            "Document processing ownership could not be established."
        )

    storage_key = document.storage_key

    provider = embedding_provider
    owns_provider = provider is None

    try:
        if provider is None:
            provider = create_embedding_provider()

        pdf_path = get_stored_document_path(
            storage_key,
            storage_dir=storage_dir,
        )

        extraction = extract_pdf_text(pdf_path)

        if not extraction.has_extractable_text:
            raise DocumentProcessingError(
                "The PDF contains no extractable text."
            )

        chunks = chunk_extracted_pdf(extraction)

        if not chunks:
            raise DocumentProcessingError(
                "No text chunks could be generated from the PDF."
            )

        chunk_texts = [chunk.content for chunk in chunks]

        embedding_response = await provider.embed(chunk_texts)

        expected_dimensions = get_settings().embedding_dimensions

        if embedding_response.dimensions != expected_dimensions:
            raise DocumentProcessingError(
                "Embedding provider returned unexpected dimensions."
            )

        if expected_dimensions != EMBEDDING_DIMENSIONS:
            raise DocumentProcessingError(
                "Configured embedding dimensions do not match the database."
            )

        _validate_embeddings(
            embedding_response.embeddings,
            expected_count=len(chunks),
            expected_dimensions=EMBEDDING_DIMENSIONS,
        )

        # Verify ownership before persisting any chunks.
        current_document = db.execute(
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
        ).scalar_one_or_none()

        if current_document is None:
            raise DocumentNotFoundError(
                "Document was deleted during processing."
            )

        if (
            current_document.status != "processing"
            or current_document.processing_token != processing_token
        ):
            raise DocumentLeaseLostError(
                "Document processing lease was lost."
            )

        db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id
            )
        )

        document_chunks = [
            DocumentChunk(
                document_id=document_id,
                workspace_id=current_document.workspace_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                token_count=chunk.token_count,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                embedding=list(embedding),
            )
            for chunk, embedding in zip(
                chunks,
                embedding_response.embeddings,
                strict=True,
            )
        ]

        db.add_all(document_chunks)

        current_document.page_count = extraction.page_count
        current_document.chunk_count = len(document_chunks)
        current_document.status = "completed"
        current_document.error_message = None
        current_document.processing_token = None
        current_document.processing_lease_expires_at = None

        db.commit()

        logger.info(
            "Document processing completed: document_id=%s pages=%s chunks=%s",
            document_id,
            extraction.page_count,
            len(document_chunks),
        )

        return DocumentProcessingResult(
            document_id=document_id,
            status="completed",
            page_count=extraction.page_count,
            chunk_count=len(document_chunks),
        )

    except Exception as exc:
        db.rollback()

        if not isinstance(exc, DocumentLeaseLostError):
            _mark_document_failed(
                db,
                document_id,
                processing_token,
                exc,
            )

        logger.exception(
            "Document processing failed: document_id=%s",
            document_id,
        )

        if isinstance(exc, DocumentProcessingError):
            raise

        raise DocumentProcessingError(
            "Document processing failed."
        ) from exc

    finally:
        if owns_provider and provider is not None:
            try:
                await provider.close()
            except Exception:
                logger.exception(
                    "Failed to close embedding provider: document_id=%s",
                    document_id,
                )
