
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import uuid4

import pytest

from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
    EmbeddingQuotaExceededError,
    EmbeddingTimeoutError,
)
from app.modules.documents.processing import (
    DocumentAlreadyProcessingError,
    DocumentNotFoundError,
    DocumentProcessingError,
)
from app.workers import tasks as worker_tasks


class RetryRequested(Exception):
    """Represents a Celery retry request in unit tests."""


def configure_worker(monkeypatch, tmp_path: Path, workspace_id):
    """Configure mocked database and application dependencies."""

    db = Mock()
    db.scalar.return_value = workspace_id

    session_context = MagicMock()
    session_context.__enter__.return_value = db

    session_factory = Mock(return_value=session_context)

    initialize_database = Mock()

    monkeypatch.setattr(
        worker_tasks.database_session,
        "initialize_database",
        initialize_database,
    )
    monkeypatch.setattr(
        worker_tasks.database_session,
        "SessionLocal",
        session_factory,
    )
    monkeypatch.setattr(
        worker_tasks,
        "get_settings",
        lambda: SimpleNamespace(document_storage_dir=tmp_path),
    )

    return db, session_context, initialize_database, session_factory


def make_task_arguments(workspace_id=None):
    """Build valid UUID arguments for a worker task."""

    document_id = uuid4()
    workspace_id = workspace_id or uuid4()
    event_id = uuid4()

    return {
        "document_id": str(document_id),
        "workspace_id": str(workspace_id),
        "event_id": str(event_id),
    }


def test_process_document_task_success(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    db, session_context, initialize_database, session_factory = (
        configure_worker(monkeypatch, tmp_path, workspace_id)
    )

    processing_result = SimpleNamespace(
        document_id=arguments["document_id"],
        status="completed",
        page_count=3,
        chunk_count=8,
    )

    async def fake_process_document(
        db_session,
        document_id,
        *,
        storage_dir,
    ):
        assert db_session is db
        assert str(document_id) == arguments["document_id"]
        assert storage_dir == tmp_path
        return processing_result

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    result = worker_tasks.process_document_task.run(**arguments)

    assert result == {
        "document_id": arguments["document_id"],
        "event_id": arguments["event_id"],
        "status": "completed",
        "page_count": 3,
        "chunk_count": 8,
    }

    initialize_database.assert_called_once_with()
    session_factory.assert_called_once_with()
    db.scalar.assert_called_once()
    session_context.__exit__.assert_called_once()


def test_process_document_task_rejects_workspace_mismatch(
    monkeypatch,
    tmp_path,
):
    actual_workspace_id = uuid4()
    different_workspace_id = uuid4()

    arguments = make_task_arguments(different_workspace_id)

    _, session_context, _, _ = configure_worker(
        monkeypatch,
        tmp_path,
        actual_workspace_id,
    )

    process_document = AsyncMock()

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        process_document,
    )

    with pytest.raises(ValueError, match="workspace does not match"):
        worker_tasks.process_document_task.run(**arguments)

    process_document.assert_not_awaited()
    session_context.__exit__.assert_called_once()


def test_process_document_task_retries_transient_embedding_failure(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    configure_worker(monkeypatch, tmp_path, workspace_id)

    async def fake_process_document(*args, **kwargs):
        try:
            raise EmbeddingTimeoutError("Embedding provider timed out")
        except EmbeddingTimeoutError as exc:
            raise DocumentProcessingError(
                "Document embedding failed"
            ) from exc

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    retry_signal = RetryRequested("Retry scheduled")
    retry_mock = Mock(return_value=retry_signal)

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    with pytest.raises(RetryRequested, match="Retry scheduled"):
        worker_tasks.process_document_task.run(**arguments)

    retry_mock.assert_called_once()

    retry_kwargs = retry_mock.call_args.kwargs

    assert retry_kwargs["countdown"] == 2
    assert isinstance(
        retry_kwargs["exc"],
        DocumentProcessingError,
    )


def test_process_document_task_does_not_retry_permanent_failure(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    configure_worker(monkeypatch, tmp_path, workspace_id)

    async def fake_process_document(*args, **kwargs):
        try:
            raise EmbeddingAuthenticationError(
                "Invalid embedding API credentials"
            )
        except EmbeddingAuthenticationError as exc:
            raise DocumentProcessingError(
                "Document processing failed"
            ) from exc

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    retry_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    with pytest.raises(
        DocumentProcessingError,
        match="Document processing failed",
    ):
        worker_tasks.process_document_task.run(**arguments)

    retry_mock.assert_not_called()


def test_process_document_task_does_not_retry_quota_failure(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    configure_worker(monkeypatch, tmp_path, workspace_id)

    async def fake_process_document(*args, **kwargs):
        try:
            raise EmbeddingQuotaExceededError(
                "Embedding provider quota has been exhausted"
            )
        except EmbeddingQuotaExceededError as exc:
            raise DocumentProcessingError(
                "Document processing failed"
            ) from exc

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    retry_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    with pytest.raises(
        DocumentProcessingError,
        match="Document processing failed",
    ):
        worker_tasks.process_document_task.run(**arguments)

    retry_mock.assert_not_called()

def test_process_document_task_retries_when_already_processing(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    configure_worker(monkeypatch, tmp_path, workspace_id)

    async def fake_process_document(*args, **kwargs):
        raise DocumentAlreadyProcessingError(
            "Document is already being processed.",
            retry_after_seconds=1801,
        )

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    retry_signal = RetryRequested("Duplicate processing retry")
    retry_mock = Mock(return_value=retry_signal)

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    with pytest.raises(RetryRequested):
        worker_tasks.process_document_task.run(**arguments)

    retry_mock.assert_called_once()

    assert retry_mock.call_args.kwargs["countdown"] == 1801


def test_process_document_task_does_not_retry_after_exhaustion(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    configure_worker(monkeypatch, tmp_path, workspace_id)

    async def fake_process_document(*args, **kwargs):
        try:
            raise EmbeddingTimeoutError("Provider timeout")
        except EmbeddingTimeoutError as exc:
            raise DocumentProcessingError(
                "Processing failed after provider timeout"
            ) from exc

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        fake_process_document,
    )

    retry_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    task = worker_tasks.process_document_task
    task.push_request(retries=worker_tasks.MAX_RETRIES)

    try:
        with pytest.raises(
            DocumentProcessingError,
            match="Processing failed after provider timeout",
        ):
            task.run(**arguments)
    finally:
        task.pop_request()

    retry_mock.assert_not_called()


def test_process_document_task_rejects_invalid_uuid(
    monkeypatch,
):
    initialize_database = Mock()

    monkeypatch.setattr(
        worker_tasks.database_session,
        "initialize_database",
        initialize_database,
    )

    arguments = {
        "document_id": "not-a-valid-uuid",
        "workspace_id": str(uuid4()),
        "event_id": str(uuid4()),
    }

    with pytest.raises(ValueError):
        worker_tasks.process_document_task.run(**arguments)

    initialize_database.assert_not_called()


def test_process_document_task_does_not_retry_missing_document(
    monkeypatch,
    tmp_path,
):
    workspace_id = uuid4()
    arguments = make_task_arguments(workspace_id)

    db, _, _, _ = configure_worker(
        monkeypatch,
        tmp_path,
        workspace_id,
    )
    db.scalar.return_value = None

    async def fake_process_document(*args, **kwargs):
        raise DocumentNotFoundError("Document not found")

    process_document = AsyncMock(
        side_effect=fake_process_document,
    )

    monkeypatch.setattr(
        worker_tasks,
        "process_document",
        process_document,
    )

    retry_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.process_document_task,
        "retry",
        retry_mock,
    )

    with pytest.raises(
        DocumentNotFoundError,
        match="Document not found",
    ):
        worker_tasks.process_document_task.run(**arguments)

    process_document.assert_awaited_once()
    retry_mock.assert_not_called()
