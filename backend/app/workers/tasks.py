
import asyncio
import logging
from uuid import UUID

from celery import Task
from celery.signals import worker_process_shutdown, worker_shutdown
from sqlalchemy import select

from app.core.config import get_settings
from app.database import session as database_session
from app.embeddings.exceptions import (
    EmbeddingConnectionError,
    EmbeddingRateLimitError,
    EmbeddingTimeoutError,
)
from app.modules.documents.models import Document
from app.modules.documents.processing import (
    DocumentAlreadyProcessingError,
    DocumentProcessingError,
    process_document,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

def _dispose_worker_database(
    sender: object | None = None,
    **kwargs: object,
) -> None:
    """Dispose of database connections when a Celery worker exits."""

    logger.info("Celery worker shutdown detected. Disposing database.")

    try:
        database_session.dispose_database()
    except Exception:
        logger.exception(
            "Failed to dispose the Celery worker database engine."
        )



# Clean up database connections in prefork child processes.
worker_process_shutdown.connect(
    _dispose_worker_database,
    weak=False,
)

# Clean up the main worker process during graceful shutdown.
worker_shutdown.connect(
    _dispose_worker_database,
    weak=False,
)

DOCUMENT_PROCESS_TASK = "app.workers.tasks.process_document_task"

MAX_RETRIES = 5
BASE_RETRY_SECONDS = 2
MAX_RETRY_SECONDS = 300

TRANSIENT_EMBEDDING_ERRORS = (
    EmbeddingRateLimitError,
    EmbeddingTimeoutError,
    EmbeddingConnectionError,
)


def _find_transient_error(
    error: BaseException,
) -> BaseException | None:
    """Find a retryable provider exception in an exception chain."""

    visited: set[int] = set()
    current: BaseException | None = error

    while current is not None and id(current) not in visited:
        visited.add(id(current))

        if isinstance(current, TRANSIENT_EMBEDDING_ERRORS):
            return current

        current = current.__cause__ or current.__context__

    return None


def _retry_delay(retries: int) -> int:
    """Calculate bounded exponential retry delay."""

    return min(
        BASE_RETRY_SECONDS * (2**retries),
        MAX_RETRY_SECONDS,
    )


@celery_app.task(
    bind=True,
    name=DOCUMENT_PROCESS_TASK,
    max_retries=MAX_RETRIES,
    acks_late=True,
)
def process_document_task(
    self: Task,
    document_id: str,
    workspace_id: str,
    event_id: str,
) -> dict[str, str | int]:
    """
    Process an uploaded PDF in a Celery worker.

    Each task execution creates its own database session.
    Transient embedding-provider failures are retried.
    """

    parsed_document_id = UUID(document_id)
    parsed_workspace_id = UUID(workspace_id)
    parsed_event_id = UUID(event_id)

    logger.info(
        "Document processing task started: "
        "document_id=%s event_id=%s retry=%s",
        parsed_document_id,
        parsed_event_id,
        self.request.retries,
    )

    database_session.initialize_database()

    session_factory = database_session.SessionLocal

    if session_factory is None:
        raise RuntimeError(
            "Database session factory was not initialized."
        )

    try:
        with session_factory() as db:
            stored_workspace_id = db.scalar(
                select(Document.workspace_id).where(
                    Document.id == parsed_document_id,
                )
            )

            if stored_workspace_id is not None:
                if stored_workspace_id != parsed_workspace_id:
                    raise ValueError(
                        "Document workspace does not match "
                        "the processing event."
                    )

            result = asyncio.run(
                process_document(
                    db,
                    parsed_document_id,
                    storage_dir=get_settings().document_storage_dir,
                )
            )

        logger.info(
            "Document processing task completed: "
            "document_id=%s event_id=%s status=%s",
            parsed_document_id,
            parsed_event_id,
            result.status,
        )

        return {
            "document_id": str(result.document_id),
            "event_id": str(parsed_event_id),
            "status": result.status,
            "page_count": result.page_count,
            "chunk_count": result.chunk_count,
        }

    except DocumentAlreadyProcessingError as exc:
        if self.request.retries >= MAX_RETRIES:
            logger.exception(
                "Document remained in processing state after retries: "
                "document_id=%s",
                parsed_document_id,
            )
            raise

        logger.warning(
            "Document is already being processed; retrying: "
            "document_id=%s retry=%s delay=%s",
            parsed_document_id,
            self.request.retries,
            exc.retry_after_seconds,
        )

        raise self.retry(
            exc=exc,
            countdown=exc.retry_after_seconds,
        ) from exc

    except DocumentProcessingError as exc:
        transient_error = _find_transient_error(exc)

        if transient_error is None:
            logger.exception(
                "Permanent document processing failure: document_id=%s",
                parsed_document_id,
            )
            raise

        if self.request.retries >= MAX_RETRIES:
            logger.exception(
                "Document processing retries exhausted: document_id=%s",
                parsed_document_id,
            )
            raise

        countdown = _retry_delay(self.request.retries)

        logger.warning(
            "Transient embedding failure; scheduling retry: "
            "document_id=%s retry=%s delay=%s error=%s",
            parsed_document_id,
            self.request.retries,
            countdown,
            type(transient_error).__name__,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        ) from exc
