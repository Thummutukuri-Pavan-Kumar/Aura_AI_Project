
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.documents.models import Document, DocumentChunk


def register_and_login(client, *, email: str) -> tuple[dict, str]:
    """Register a user and return their profile and access token."""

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

    return (
        registration.json()["user"],
        login.json()["access_token"],
    )


def auth_headers(token: str) -> dict[str, str]:
    """Build an authorization header."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client, token: str) -> dict:
    """Create a workspace through the API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": f"Document Workspace {uuid4().hex[:8]}"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201

    return response.json()


def create_document(
    db_session: Session,
    *,
    workspace_id: str,
    uploaded_by: str,
    **overrides,
) -> Document:
    """Create and flush a document directly in the database."""

    document_data = {
        "workspace_id": UUID(workspace_id),
        "uploaded_by": UUID(uploaded_by),
        "original_filename": "research-paper.pdf",
        "storage_key": f"documents/{uuid4()}.pdf",
        "content_type": "application/pdf",
        "file_size_bytes": 2048,
        "sha256": "a" * 64,
        **overrides,
    }

    document = Document(**document_data)

    db_session.add(document)
    db_session.flush()

    return document


def create_document_chunk(
    db_session: Session,
    *,
    document: Document,
    chunk_index: int = 0,
    content: str = "AURA AI document processing test content.",
    token_count: int = 10,
    page_start: int | None = 1,
    page_end: int | None = 1,
    **overrides,
) -> DocumentChunk:
    """Create and flush a document chunk."""

    chunk = DocumentChunk(
        document_id=document.id,
        workspace_id=document.workspace_id,
        chunk_index=chunk_index,
        content=content,
        token_count=token_count,
        page_start=page_start,
        page_end=page_end,
        **overrides,
    )

    db_session.add(chunk)
    db_session.flush()

    return chunk


# ---------------------------------------------------------------------------
# Document creation
# ---------------------------------------------------------------------------


def test_document_can_be_created(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-create@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    assert document.id is not None
    assert str(document.workspace_id) == workspace["id"]
    assert str(document.uploaded_by) == user["id"]
    assert document.original_filename == "research-paper.pdf"
    assert document.content_type == "application/pdf"
    assert document.file_size_bytes == 2048
    assert document.status == "uploaded"
    assert document.chunk_count == 0


def test_document_workspace_relationship(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-workspace@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    assert document.workspace is not None
    assert str(document.workspace.id) == workspace["id"]


# ---------------------------------------------------------------------------
# Document validation constraints
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "invalid"},
        {"file_size_bytes": 0},
        {"file_size_bytes": -1},
        {"page_count": -1},
        {"sha256": "invalid"},
    ],
)
def test_document_rejects_invalid_database_values(
    test_client,
    db_session: Session,
    overrides: dict,
):
    user, token = register_and_login(
        test_client,
        email=f"invalid-document-{uuid4()}@example.com",
    )

    workspace = create_workspace(test_client, token)

    document_data = {
        "workspace_id": UUID(workspace["id"]),
        "uploaded_by": UUID(user["id"]),
        "original_filename": "invalid.pdf",
        "storage_key": f"documents/{uuid4()}.pdf",
        "content_type": "application/pdf",
        "file_size_bytes": 2048,
        "sha256": "a" * 64,
    }

    document_data.update(overrides)

    document = Document(**document_data)

    db_session.add(document)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()


# ---------------------------------------------------------------------------
# Document chunks
# ---------------------------------------------------------------------------


def test_document_can_have_multiple_chunks(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-chunks@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=0,
        content="First document section.",
        token_count=5,
        page_start=1,
        page_end=1,
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=1,
        content="Second document section.",
        token_count=6,
        page_start=2,
        page_end=2,
    )

    db_session.expire(document, ["chunks"])

    assert len(document.chunks) == 2
    assert [chunk.chunk_index for chunk in document.chunks] == [0, 1]


def test_document_chunks_are_ordered_by_chunk_index(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-chunk-order@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    # Insert in a deliberately different order.
    create_document_chunk(
        db_session,
        document=document,
        chunk_index=2,
        content="Third section.",
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=0,
        content="First section.",
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=1,
        content="Second section.",
    )

    db_session.expire(document, ["chunks"])

    assert [chunk.chunk_index for chunk in document.chunks] == [0, 1, 2]


# ---------------------------------------------------------------------------
# Chunk validation constraints
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"chunk_index": -1},
        {"content": ""},
        {"content": "   "},
        {"token_count": 0},
        {"token_count": -1},
        {"page_start": 0, "page_end": 1},
        {"page_start": 3, "page_end": 2},
        {"page_start": 1, "page_end": None},
        {"page_start": None, "page_end": 1},
    ],
)
def test_document_chunk_rejects_invalid_database_values(
    test_client,
    db_session: Session,
    overrides: dict,
):
    user, token = register_and_login(
        test_client,
        email=f"invalid-chunk-{uuid4()}@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    chunk_data = {
        "document_id": document.id,
        "workspace_id": document.workspace_id,
        "chunk_index": 0,
        "content": "Valid document content.",
        "token_count": 10,
        "page_start": 1,
        "page_end": 1,
    }

    chunk_data.update(overrides)

    chunk = DocumentChunk(**chunk_data)

    db_session.add(chunk)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()


def test_document_rejects_duplicate_chunk_indexes(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="duplicate-chunk-index@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=0,
    )

    duplicate = DocumentChunk(
        document_id=document.id,
        workspace_id=document.workspace_id,
        chunk_index=0,
        content="Duplicate chunk.",
        token_count=5,
        page_start=1,
        page_end=1,
    )

    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()


# ---------------------------------------------------------------------------
# Workspace isolation
# ---------------------------------------------------------------------------


def test_document_chunk_cannot_reference_another_workspace(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-isolation@example.com",
    )

    first_workspace = create_workspace(test_client, token)
    second_workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=first_workspace["id"],
        uploaded_by=user["id"],
    )

    invalid_chunk = DocumentChunk(
        document_id=document.id,
        workspace_id=UUID(second_workspace["id"]),
        chunk_index=0,
        content="This chunk belongs to another workspace.",
        token_count=10,
        page_start=1,
        page_end=1,
    )

    db_session.add(invalid_chunk)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()


# ---------------------------------------------------------------------------
# Cascading deletion
# ---------------------------------------------------------------------------


def test_deleting_document_also_deletes_its_chunks(
    test_client,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="document-cascade@example.com",
    )

    workspace = create_workspace(test_client, token)

    document = create_document(
        db_session,
        workspace_id=workspace["id"],
        uploaded_by=user["id"],
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=0,
    )

    create_document_chunk(
        db_session,
        document=document,
        chunk_index=1,
    )

    document_id = document.id

    # Execute SQL DELETE directly to verify PostgreSQL ON DELETE CASCADE.
    db_session.execute(
        delete(Document).where(Document.id == document_id)
    )

    remaining_chunks = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
    )

    assert remaining_chunks == 0
