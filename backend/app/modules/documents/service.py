
import asyncio
import logging
import unicodedata
from pathlib import Path
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.modules.activity.service import record_activity_event
from app.modules.documents.models import Document
from app.modules.documents.storage import (
    DocumentStorageError,
    StoredDocument,
    finalize_quarantined_document,
    quarantine_stored_document,
    restore_quarantined_document,
    store_document,
)
from app.modules.outbox.models import OutboxEvent

logger = logging.getLogger(__name__)

PDF_CONTENT_TYPE = "application/pdf"
MAX_FILENAME_LENGTH = 255


class DocumentAlreadyExistsError(Exception):
    """Raised when an identical document already exists in a workspace."""

    def __init__(self, document_id: UUID) -> None:
        self.document_id = document_id
        super().__init__(
            "An identical document already exists in this workspace."
        )


class InvalidDocumentFilenameError(Exception):
    """Raised when an uploaded document has an invalid filename."""


class DocumentNotFoundError(Exception):
    """Raised when a document does not exist in the requested workspace."""


class DocumentPermissionError(Exception):
    """Raised when a user cannot perform an operation on a document."""


def _sanitize_filename(filename: str | None) -> str:
    """Sanitize an uploaded filename for safe metadata storage."""

    if not filename:
        raise InvalidDocumentFilenameError(
            "A document filename is required."
        )

    normalized = filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]

    normalized = "".join(
        character
        for character in normalized
        if unicodedata.category(character) != "Cc"
    ).strip()

    if not normalized:
        raise InvalidDocumentFilenameError(
            "The document filename is invalid."
        )

    if not normalized.lower().endswith(".pdf"):
        raise InvalidDocumentFilenameError(
            "Only PDF documents are supported."
        )

    if len(normalized) > MAX_FILENAME_LENGTH:
        normalized = normalized[: MAX_FILENAME_LENGTH - 4] + ".pdf"

    return normalized


async def _cleanup_stored_file(
    storage_key: str,
    *,
    storage_dir: Path,
) -> None:
    """Remove a stored file without blocking the event loop."""

    from app.modules.documents.storage import delete_stored_document

    try:
        await asyncio.to_thread(
            delete_stored_document,
            storage_key,
            storage_dir=storage_dir,
        )
    except DocumentStorageError:
        logger.exception(
            "Document cleanup failed: storage_key=%s",
            storage_key,
        )


async def upload_document(
    db: Session,
    *,
    workspace_id: UUID,
    uploaded_by: UUID,
    upload_file: UploadFile,
    storage_dir: Path,
    max_size_bytes: int,
) -> Document:
    """
    Store a PDF and create its database record.

    Duplicate detection is scoped to the workspace. A PostgreSQL
    transaction-level advisory lock serializes uploads with the same
    workspace ID and SHA-256 hash.

    The uploaded file is removed if database persistence fails.
    """

    try:
        original_filename = _sanitize_filename(upload_file.filename)
    except InvalidDocumentFilenameError:
        await upload_file.close()
        raise

    try:
        stored_document: StoredDocument = await store_document(
            upload_file,
            storage_dir=storage_dir,
            max_size_bytes=max_size_bytes,
        )
    except Exception:
        db.rollback()
        raise

    committed = False

    try:
        lock_key = (
            f"aura-document:{workspace_id}:{stored_document.sha256}"
        )

        db.execute(
            text(
                """
                SELECT pg_advisory_xact_lock(
                    hashtextextended(:lock_key, 0)
                )
                """
            ),
            {"lock_key": lock_key},
        )

        existing_document = db.scalar(
            select(Document).where(
                Document.workspace_id == workspace_id,
                Document.sha256 == stored_document.sha256,
            )
        )

        if existing_document is not None:
            raise DocumentAlreadyExistsError(existing_document.id)

        document = Document(
            workspace_id=workspace_id,
            uploaded_by=uploaded_by,
            original_filename=original_filename,
            storage_key=stored_document.storage_key,
            content_type=PDF_CONTENT_TYPE,
            file_size_bytes=stored_document.file_size_bytes,
            sha256=stored_document.sha256,
            status="queued",
        )

        db.add(document)

        # Generate the document UUID before recording related events.
        db.flush()

        record_activity_event(
            db,
            workspace_id=workspace_id,
            actor_id=uploaded_by,
            event_type="document.uploaded",
            resource_type="document",
            resource_id=document.id,
        )

        outbox_event = OutboxEvent(
            event_type="document.process",
            aggregate_type="document",
            aggregate_id=document.id,
            idempotency_key=f"document.process:{document.id}",
            payload={
                "document_id": str(document.id),
                "workspace_id": str(workspace_id),
            },
        )

        db.add(outbox_event)

        # Both records are persisted in one database transaction.
        db.commit()
        committed = True

        db.refresh(document)

        logger.info(
            "Document uploaded: document_id=%s workspace_id=%s "
            "uploaded_by=%s size=%s",
            document.id,
            workspace_id,
            uploaded_by,
            stored_document.file_size_bytes,
        )

        return document

    except DocumentAlreadyExistsError:
        if not committed:
            db.rollback()

            await _cleanup_stored_file(
                stored_document.storage_key,
                storage_dir=storage_dir,
            )

        logger.info(
            "Duplicate document rejected: workspace_id=%s sha256=%s",
            workspace_id,
            stored_document.sha256,
        )
        raise

    except Exception:
        if not committed:
            db.rollback()

            await _cleanup_stored_file(
                stored_document.storage_key,
                storage_dir=storage_dir,
            )

        logger.exception(
            "Document upload failed: workspace_id=%s",
            workspace_id,
        )
        raise


def list_workspace_documents(
    db: Session,
    *,
    workspace_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Document], int]:
    """Return a paginated list of documents belonging to a workspace."""

    if page < 1:
        raise ValueError("Page must be greater than or equal to 1.")

    if not 1 <= page_size <= 100:
        raise ValueError("Page size must be between 1 and 100.")

    total = db.scalar(
        select(func.count(Document.id)).where(
            Document.workspace_id == workspace_id,
        )
    )

    documents = db.scalars(
        select(Document)
        .where(Document.workspace_id == workspace_id)
        .order_by(
            Document.created_at.desc(),
            Document.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return list(documents), total or 0


def get_workspace_document(
    db: Session,
    *,
    workspace_id: UUID,
    document_id: UUID,
) -> Document:
    """Retrieve a document without crossing workspace boundaries."""

    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.workspace_id == workspace_id,
        )
    )

    if document is None:
        raise DocumentNotFoundError(
            "Document not found in this workspace."
        )

    return document


async def delete_workspace_document(
    db: Session,
    *,
    workspace_id: UUID,
    document_id: UUID,
    requesting_user_id: UUID,
    requesting_user_role: str,
    storage_dir: Path,
) -> UUID:
    """
    Delete a document using a recoverable filesystem workflow.

    Owners and admins can delete any document in their workspace.
    Regular members can delete only documents they uploaded.

    The PDF is first moved into quarantine. If the database transaction
    fails, the file is restored to its original storage key.
    """

    document = db.scalar(
        select(Document)
        .where(
            Document.id == document_id,
            Document.workspace_id == workspace_id,
        )
        .with_for_update()
    )

    if document is None:
        raise DocumentNotFoundError(
            "Document not found in this workspace."
        )

    if requesting_user_role not in {"owner", "admin", "member"}:
        raise DocumentPermissionError(
            "You do not have permission to delete this document."
        )

    if (
        requesting_user_role == "member"
        and document.uploaded_by != requesting_user_id
    ):
        raise DocumentPermissionError(
            "You can delete only documents you uploaded."
        )

    storage_key = document.storage_key
    quarantine_key: str | None = None

    try:
        quarantine_key = await asyncio.to_thread(
            quarantine_stored_document,
            storage_key,
            storage_dir=storage_dir,
        )

        record_activity_event(
            db,
            workspace_id=workspace_id,
            actor_id=requesting_user_id,
            event_type="document.deleted",
            resource_type="document",
            resource_id=document.id,
        )

        db.delete(document)
        db.commit()

    except Exception:
        db.rollback()

        if quarantine_key is not None:
            try:
                await asyncio.to_thread(
                    restore_quarantined_document,
                    storage_key,
                    quarantine_key,
                    storage_dir=storage_dir,
                )
            except DocumentStorageError:
                logger.critical(
                    "Document restoration failed after database deletion "
                    "failure: document_id=%s storage_key=%s "
                    "quarantine_key=%s",
                    document_id,
                    storage_key,
                    quarantine_key,
                    exc_info=True,
                )

        logger.exception(
            "Document deletion failed: document_id=%s workspace_id=%s",
            document_id,
            workspace_id,
        )
        raise

    if quarantine_key is not None:
        try:
            await asyncio.to_thread(
                finalize_quarantined_document,
                quarantine_key,
                storage_dir=storage_dir,
            )
        except DocumentStorageError:
            # The database deletion has already committed. Do not report
            # failure to the client; the leftover quarantine file can be
            # handled by a future storage recovery process.
            logger.exception(
                "Document deleted from database, but quarantine cleanup "
                "failed: document_id=%s quarantine_key=%s",
                document_id,
                quarantine_key,
            )

    logger.info(
        "Document deleted: document_id=%s workspace_id=%s "
        "deleted_by=%s",
        document_id,
        workspace_id,
        requesting_user_id,
    )

    return document_id
