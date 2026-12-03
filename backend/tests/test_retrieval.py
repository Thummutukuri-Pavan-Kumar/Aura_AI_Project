
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.exceptions import EmbeddingResponseError
from app.embeddings.schemas import EmbeddingResponse
from app.modules.documents.models import Document, DocumentChunk
from app.modules.retrieval.service import retrieve_relevant_chunks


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
        json={"name": f"Retrieval Workspace {uuid4().hex[:8]}"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    return response.json()


def create_completed_document(
    db: Session,
    *,
    workspace_id: UUID,
    uploaded_by: UUID,
    filename: str,
) -> Document:
    document = Document(
        workspace_id=workspace_id,
        uploaded_by=uploaded_by,
        original_filename=filename,
        storage_key=f"{uuid4().hex}.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256=uuid4().hex + uuid4().hex,
        status="completed",
        page_count=2,
    )
    db.add(document)
    db.flush()
    return document


def create_chunk(
    db: Session,
    *,
    document: Document,
    index: int,
    content: str,
    embedding: list[float],
) -> DocumentChunk:
    chunk = DocumentChunk(
        document_id=document.id,
        workspace_id=document.workspace_id,
        chunk_index=index,
        content=content,
        token_count=10,
        page_start=1,
        page_end=1,
        embedding=embedding,
    )
    db.add(chunk)
    db.flush()
    return chunk


class FakeEmbeddingProvider:
    """Return a predictable query embedding."""

    def __init__(
        self,
        vector: list[float] | None = None,
        *,
        dimensions: int | None = None,
    ) -> None:
        self.vector = vector or [1.0] + [0.0] * (
            settings.embedding_dimensions - 1
        )
        self.dimensions = (
            dimensions
            if dimensions is not None
            else settings.embedding_dimensions
        )
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        self.calls.append(texts)

        return EmbeddingResponse(
            embeddings=(tuple(self.vector),),
            model=settings.embedding_model,
            dimensions=self.dimensions,
            total_tokens=5,
        )

    async def close(self) -> None:
        pass


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_retrieval_ranks_chunks_and_enforces_workspace_isolation(
    test_client,
    db_session: Session,
    monkeypatch,
):
    user, token = register_and_login(
        test_client,
        email="retrieval-isolation@example.com",
    )

    workspace_a = create_workspace(test_client, token)
    workspace_b = create_workspace(test_client, token)

    workspace_a_id = UUID(workspace_a["id"])
    workspace_b_id = UUID(workspace_b["id"])
    user_id = UUID(user["id"])

    document_a = create_completed_document(
        db_session,
        workspace_id=workspace_a_id,
        uploaded_by=user_id,
        filename="workspace-a.pdf",
    )

    document_b = create_completed_document(
        db_session,
        workspace_id=workspace_b_id,
        uploaded_by=user_id,
        filename="workspace-b.pdf",
    )

    dimensions = settings.embedding_dimensions

    exact_match = [1.0] + [0.0] * (dimensions - 1)
    good_match = [0.8, 0.6] + [0.0] * (dimensions - 2)
    weak_match = [0.0, 1.0] + [0.0] * (dimensions - 2)

    exact_chunk = create_chunk(
        db_session,
        document=document_a,
        index=0,
        content="Exact matching document content.",
        embedding=exact_match,
    )

    good_chunk = create_chunk(
        db_session,
        document=document_a,
        index=1,
        content="Relevant document content.",
        embedding=good_match,
    )

    create_chunk(
        db_session,
        document=document_a,
        index=2,
        content="Unrelated document content.",
        embedding=weak_match,
    )

    create_chunk(
        db_session,
        document=document_b,
        index=0,
        content="Private content from another workspace.",
        embedding=exact_match,
    )

    monkeypatch.setattr(
        settings,
        "retrieval_min_similarity",
        0.25,
    )

    provider = FakeEmbeddingProvider()

    query = "Find relevant information"

    embedding_response = await provider.embed([query])

    results = retrieve_relevant_chunks(
        db_session,
        workspace_id=workspace_a_id,
        query_embedding=embedding_response.embeddings[0],
        top_k=5,
    )

    assert len(results) == 2

    assert results[0].chunk_id == exact_chunk.id
    assert results[1].chunk_id == good_chunk.id

    assert results[0].similarity == pytest.approx(1.0)
    assert results[1].similarity == pytest.approx(0.8)

    assert all(
        result.document_id == document_a.id
        for result in results
    )

    assert all(
        "another workspace" not in result.content
        for result in results
    )

    assert provider.calls == [[query]]


@pytest.mark.anyio
async def test_retrieval_excludes_incomplete_documents(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="retrieval-status@example.com",
    )

    workspace = create_workspace(test_client, token)
    workspace_id = UUID(workspace["id"])

    document = Document(
        workspace_id=workspace_id,
        uploaded_by=UUID(user["id"]),
        original_filename="processing.pdf",
        storage_key=f"{uuid4().hex}.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256=uuid4().hex + uuid4().hex,
        status="processing",
    )
    db_session.add(document)
    db_session.flush()

    create_chunk(
        db_session,
        document=document,
        index=0,
        content="This document is still processing.",
        embedding=[1.0] + [0.0] * (
            settings.embedding_dimensions - 1
        ),
    )

    provider = FakeEmbeddingProvider()

    embedding_response = await provider.embed(
        ["Find information"]
    )

    results = retrieve_relevant_chunks(
        db_session,
        workspace_id=workspace_id,
        query_embedding=embedding_response.embeddings[0],
    )

    assert results == []
    assert provider.calls == [["Find information"]]


def test_retrieval_rejects_invalid_embedding_dimensions():
    with pytest.raises(EmbeddingResponseError):
        retrieve_relevant_chunks(
            db=None,
            workspace_id=uuid4(),
            query_embedding=[0.1, 0.2],
        )


def test_retrieval_rejects_non_finite_embedding_values():
    invalid_embedding = [0.0] * settings.embedding_dimensions
    invalid_embedding[0] = float("nan")

    with pytest.raises(
        EmbeddingResponseError,
        match="invalid values",
    ):
        retrieve_relevant_chunks(
            db=None,
            workspace_id=uuid4(),
            query_embedding=invalid_embedding,
        )
