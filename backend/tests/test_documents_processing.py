
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.embeddings.schemas import EmbeddingResponse
from app.modules.documents.chunking import TextChunk
from app.modules.documents.extraction import (
    ExtractedPage,
    InvalidPDFError,
    PDFExtractionResult,
)
from app.modules.documents.models import Document, DocumentChunk
from app.modules.documents.processing import (
    DocumentAlreadyProcessingError,
    DocumentLeaseLostError,
    DocumentProcessingError,
    process_document,
)


def register_and_login(client, *, email: str) -> tuple[dict, str]:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert login.status_code == 200

    return registration.json()["user"], login.json()["access_token"]


def create_workspace(client, token: str) -> dict:
    response = client.post(
        "/api/v1/workspaces",
        json={"name": f"Processing Workspace {uuid4().hex[:8]}"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    return response.json()


def create_document(
    db_session: Session,
    *,
    workspace_id: str,
    uploaded_by: str,
    status: str = "uploaded",
) -> Document:
    document = Document(
        workspace_id=UUID(workspace_id),
        uploaded_by=UUID(uploaded_by),
        original_filename="research-paper.pdf",
        storage_key=f"{uuid4().hex}.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256=uuid4().hex + uuid4().hex,
        status=status,
    )
    db_session.add(document)
    db_session.flush()
    return document


class FakeEmbeddingProvider:
    """Predictable embedding provider for processing tests."""

    def __init__(self, dimensions: int = 1536) -> None:
        self.dimensions = dimensions
        self.embed_calls: list[list[str]] = []
        self.close_called = False

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        self.embed_calls.append(texts)

        vectors = tuple(
            tuple([0.1] * self.dimensions)
            for _ in texts
        )

        return EmbeddingResponse(
            embeddings=vectors,
            model="text-embedding-3-small",
            dimensions=self.dimensions,
            total_tokens=20,
        )

    async def close(self) -> None:
        self.close_called = True


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def processing_chunks() -> tuple[TextChunk, ...]:
    return (
        TextChunk(
            chunk_index=0,
            content="AURA AI processes the first section.",
            token_count=8,
            page_start=1,
            page_end=1,
        ),
        TextChunk(
            chunk_index=1,
            content="AURA AI processes the second section.",
            token_count=8,
            page_start=1,
            page_end=1,
        ),
    )


@pytest.fixture
def extraction_result() -> PDFExtractionResult:
    return PDFExtractionResult(
        page_count=1,
        pages=(
            ExtractedPage(
                page_number=1,
                text="AURA AI document processing test content.",
            ),
        ),
    )


@pytest.mark.anyio
async def test_process_document_persists_chunks_and_embeddings(
    test_client,
    db_session: Session,
    tmp_path,
    monkeypatch,
    processing_chunks,
    extraction_result,
):
    user, token = register_and_login(
        test_client,
        email="processing-success@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )
    document_id = document.id

    import app.modules.documents.processing as processing

    monkeypatch.setattr(
        processing,
        "get_stored_document_path",
        lambda storage_key, *, storage_dir: tmp_path / "research-paper.pdf",
    )
    monkeypatch.setattr(
        processing,
        "extract_pdf_text",
        lambda pdf_path: extraction_result,
    )
    monkeypatch.setattr(
        processing,
        "chunk_extracted_pdf",
        lambda extraction: processing_chunks,
    )

    provider = FakeEmbeddingProvider()

    result = await process_document(
        db_session,
        document_id,
        storage_dir=tmp_path,
        embedding_provider=provider,
    )

    assert result.document_id == document_id
    assert result.status == "completed"
    assert result.page_count == 1
    assert result.chunk_count == 2

    persisted_document = db_session.get(Document, document_id)

    assert persisted_document is not None
    assert persisted_document.status == "completed"
    assert persisted_document.page_count == 1
    assert persisted_document.chunk_count == 2
    assert persisted_document.error_message is None

    persisted_chunks = list(
        db_session.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
    )

    assert len(persisted_chunks) == 2
    assert [chunk.chunk_index for chunk in persisted_chunks] == [0, 1]
    assert persisted_chunks[0].content == processing_chunks[0].content
    assert persisted_chunks[1].content == processing_chunks[1].content

    for chunk in persisted_chunks:
        assert chunk.embedding is not None
        assert len(chunk.embedding) == 1536

    assert len(provider.embed_calls) == 1
    assert provider.close_called is False


@pytest.mark.anyio
async def test_completed_document_processing_is_idempotent(
    test_client,
    db_session: Session,
    tmp_path,
):
    user, token = register_and_login(
        test_client,
        email="processing-idempotent@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
        status="completed",
    )
    document.page_count = 3
    document.chunk_count = 2
    document_id = document.id

    provider = FakeEmbeddingProvider()

    result = await process_document(
        db_session,
        document_id,
        storage_dir=tmp_path,
        embedding_provider=provider,
    )

    assert result.status == "completed"
    assert result.page_count == 3
    assert result.chunk_count == 2
    assert provider.embed_calls == []


@pytest.mark.anyio
async def test_processing_failure_marks_document_failed(
    test_client,
    db_session: Session,
    tmp_path,
    monkeypatch,
):
    user, token = register_and_login(
        test_client,
        email="processing-failure@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )
    document_id = document.id

    import app.modules.documents.processing as processing

    monkeypatch.setattr(
        processing,
        "get_stored_document_path",
        lambda storage_key, *, storage_dir: tmp_path / "broken.pdf",
    )

    def raise_extraction_error(pdf_path):
        raise InvalidPDFError("The PDF file is invalid.")

    monkeypatch.setattr(
        processing,
        "extract_pdf_text",
        raise_extraction_error,
    )

    provider = FakeEmbeddingProvider()

    with pytest.raises(DocumentProcessingError):
        await process_document(
            db_session,
            document_id,
            storage_dir=tmp_path,
            embedding_provider=provider,
        )

    failed_document = db_session.get(Document, document_id)

    assert failed_document is not None
    assert failed_document.status == "failed"
    assert "InvalidPDFError" in failed_document.error_message
    assert provider.embed_calls == []


@pytest.mark.anyio
async def test_expired_processing_lease_can_be_reclaimed(
    test_client,
    db_session: Session,
    tmp_path,
    monkeypatch,
    processing_chunks,
    extraction_result,
):
    user, token = register_and_login(
        test_client,
        email="processing-expired-lease@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
        status="processing",
    )
    document.processing_token = uuid4()
    document.processing_lease_expires_at = (
        db_session.scalar(select(func.now()))
        - timedelta(minutes=1)
    )
    document_id = document.id

    old_token = document.processing_token

    import app.modules.documents.processing as processing

    monkeypatch.setattr(
        processing,
        "get_stored_document_path",
        lambda storage_key, *, storage_dir: tmp_path / "research-paper.pdf",
    )
    monkeypatch.setattr(
        processing,
        "extract_pdf_text",
        lambda pdf_path: extraction_result,
    )
    monkeypatch.setattr(
        processing,
        "chunk_extracted_pdf",
        lambda extraction: processing_chunks,
    )

    provider = FakeEmbeddingProvider()

    result = await process_document(
        db_session,
        document_id,
        storage_dir=tmp_path,
        embedding_provider=provider,
    )

    recovered_document = db_session.get(Document, document_id)

    assert result.status == "completed"
    assert recovered_document is not None
    assert recovered_document.status == "completed"
    assert recovered_document.processing_token is None
    assert recovered_document.processing_lease_expires_at is None
    assert recovered_document.processing_token != old_token
    assert recovered_document.chunk_count == 2
    assert len(provider.embed_calls) == 1

@pytest.mark.anyio
async def test_stale_worker_cannot_persist_results_after_lease_reclaimed(
    test_client,
    db_session: Session,
    tmp_path,
    monkeypatch,
    processing_chunks,
    extraction_result,
):
    user, token = register_and_login(
        test_client,
        email="processing-stale-worker@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )
    document_id = document.id

    import app.modules.documents.processing as processing

    monkeypatch.setattr(
        processing,
        "get_stored_document_path",
        lambda storage_key, *, storage_dir: tmp_path / "research-paper.pdf",
    )
    monkeypatch.setattr(
        processing,
        "extract_pdf_text",
        lambda pdf_path: extraction_result,
    )
    monkeypatch.setattr(
        processing,
        "chunk_extracted_pdf",
        lambda extraction: processing_chunks,
    )

    new_processing_token = uuid4()

    class OwnershipChangingProvider(FakeEmbeddingProvider):
        async def embed(self, texts: list[str]) -> EmbeddingResponse:
            # Simulate another worker reclaiming the document.
            current_document = db_session.get(Document, document_id)
            assert current_document is not None

            current_document.processing_token = new_processing_token
            awaitable_now = db_session.scalar(select(func.now()))
            current_document.processing_lease_expires_at = (
                awaitable_now + timedelta(minutes=30)
            )
            db_session.commit()

            return await super().embed(texts)

    provider = OwnershipChangingProvider()

    with pytest.raises(DocumentLeaseLostError):
        await process_document(
            db_session,
            document_id,
            storage_dir=tmp_path,
            embedding_provider=provider,
        )

    persisted_document = db_session.get(Document, document_id)

    assert persisted_document is not None
    assert persisted_document.status == "processing"
    assert persisted_document.processing_token == new_processing_token
    assert persisted_document.processing_lease_expires_at is not None

    persisted_chunks = list(
        db_session.scalars(
            select(DocumentChunk).where(
                DocumentChunk.document_id == document_id
            )
        )
    )

    assert persisted_chunks == []

@pytest.mark.anyio
async def test_already_processing_document_is_not_processed_again(
    test_client,
    db_session: Session,
    tmp_path,
):
    user, token = register_and_login(
        test_client,
        email="processing-concurrent@example.com",
    )
    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
        status="processing",
    )
    document.processing_token = uuid4()
    document.processing_lease_expires_at = (
        db_session.scalar(select(func.now()))
        + timedelta(minutes=10)
    )
    document_id = document.id

    provider = FakeEmbeddingProvider()

    with pytest.raises(DocumentAlreadyProcessingError) as exc_info:
        await process_document(
            db_session,
            document_id,
            storage_dir=tmp_path,
            embedding_provider=provider,
        )

    assert 600 <= exc_info.value.retry_after_seconds <= 602
    assert provider.embed_calls == []
