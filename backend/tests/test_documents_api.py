
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.activity.models import ActivityEvent
from app.modules.documents.models import Document, DocumentChunk
from app.modules.outbox.models import OutboxEvent
from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceMember


def register_and_login(
    client: TestClient,
    *,
    email: str,
) -> tuple[dict, str]:
    """Register a user and return the profile and access token."""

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


def auth_headers(token: str) -> dict[str, str]:
    """Build an authorization header."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client: TestClient, token: str) -> dict:
    """Create a workspace through the API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": f"Document Test {uuid4().hex[:8]}"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201

    return response.json()


def add_workspace_member(
    db_session: Session,
    *,
    workspace_id: str,
    user_id: str,
    role: str = "member",
) -> None:
    """Add an existing user to a workspace."""

    user = db_session.get(User, user_id)
    assert user is not None

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace_id,
            user_id=user.id,
            role=role,
        )
    )
    db_session.flush()


@pytest.fixture()
def document_storage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Redirect document uploads to isolated temporary storage."""

    monkeypatch.setattr(settings, "document_storage_dir", tmp_path)

    return tmp_path


def upload_pdf(
    client: TestClient,
    *,
    workspace_id: str,
    token: str,
    filename: str = "research-paper.pdf",
    content: bytes = b"%PDF-1.4\nAURA AI test document\n",
):
    """Upload a PDF using the document API."""

    return client.post(
        f"/api/v1/workspaces/{workspace_id}/documents",
        headers=auth_headers(token),
        files={
            "file": (
                filename,
                content,
                "application/pdf",
            )
        },
    )


def document_url(workspace_id: str, document_id: str) -> str:
    """Build a document detail URL."""

    return (
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}"
    )


# ---------------------------------------------------------------------------
# Successful uploads
# ---------------------------------------------------------------------------


def test_authenticated_member_can_upload_pdf(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    user, token = register_and_login(
        test_client,
        email="upload-success@example.com",
    )
    workspace = create_workspace(test_client, token)

    pdf_content = b"%PDF-1.4\nAURA AI document upload test\n"

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        content=pdf_content,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["workspace_id"] == workspace["id"]
    assert data["original_filename"] == "research-paper.pdf"
    assert data["content_type"] == "application/pdf"
    assert data["file_size_bytes"] == len(pdf_content)
    assert data["status"] == "queued"
    assert data["chunk_count"] == 0
    assert data["sha256"]

    stored_document = db_session.get(Document, data["id"])

    assert stored_document is not None
    assert str(stored_document.uploaded_by) == user["id"]
    outbox_event = db_session.scalar(
        select(OutboxEvent).where(
            OutboxEvent.aggregate_id == stored_document.id,
            OutboxEvent.event_type == "document.process",
        )
    )

    assert outbox_event is not None
    assert outbox_event.status == "pending"
    assert outbox_event.attempts == 0
    assert outbox_event.aggregate_type == "document"
    assert outbox_event.idempotency_key == (
        f"document.process:{stored_document.id}"
    )
    assert outbox_event.payload == {
        "document_id": str(stored_document.id),
        "workspace_id": workspace["id"],
    }

    activity_events = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.uploaded",
            ActivityEvent.resource_id == stored_document.id,
        )
    ).all()

    assert len(activity_events) == 1
    assert str(activity_events[0].actor_id) == user["id"]
    assert activity_events[0].resource_type == "document"
    assert activity_events[0].event_metadata == {}

    stored_file = document_storage / stored_document.storage_key

    assert stored_file.is_file()
    assert stored_file.read_bytes() == pdf_content

    assert len(stored_document.storage_key) == 36
    assert stored_document.storage_key.endswith(".pdf")


def test_regular_workspace_member_can_upload_pdf(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, owner_token = register_and_login(
        test_client,
        email="upload-member-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="upload-member-user@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=member_token,
    )

    assert response.status_code == 201

    document = db_session.get(Document, response.json()["id"])

    assert document is not None
    assert str(document.uploaded_by) == member["id"]


# ---------------------------------------------------------------------------
# Authentication and workspace authorization
# ---------------------------------------------------------------------------


def test_document_upload_requires_authentication(
    test_client: TestClient,
):
    response = test_client.post(
        f"/api/v1/workspaces/{uuid4()}/documents",
        files={
            "file": (
                "research-paper.pdf",
                b"%PDF-1.4\nTest",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 401


def test_non_member_cannot_upload_document(
    test_client: TestClient,
    document_storage: Path,
):
    _, owner_token = register_and_login(
        test_client,
        email="upload-isolation-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="upload-isolation-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=outsider_token,
    )

    assert response.status_code == 404
    assert list(document_storage.iterdir()) == []


# ---------------------------------------------------------------------------
# File validation
# ---------------------------------------------------------------------------


def test_upload_rejects_invalid_pdf_signature(
    test_client: TestClient,
    document_storage: Path,
):
    _, token = register_and_login(
        test_client,
        email="upload-invalid-pdf@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        content=b"This is not a PDF document.",
    )

    assert response.status_code == 422
    assert list(document_storage.iterdir()) == []


def test_upload_rejects_non_pdf_filename(
    test_client: TestClient,
    document_storage: Path,
):
    _, token = register_and_login(
        test_client,
        email="upload-invalid-name@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        filename="research-paper.txt",
    )

    assert response.status_code == 422
    assert list(document_storage.iterdir()) == []


def test_upload_rejects_file_exceeding_size_limit(
    test_client: TestClient,
    document_storage: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = register_and_login(
        test_client,
        email="upload-too-large@example.com",
    )
    workspace = create_workspace(test_client, token)

    monkeypatch.setattr(settings, "document_max_size_bytes", 10)

    oversized_content = b"%PDF-1.4\n" + (b"A" * 100)

    response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        content=oversized_content,
    )

    assert response.status_code == 413
    assert list(document_storage.iterdir()) == []


# ---------------------------------------------------------------------------
# Duplicate detection and workspace isolation
# ---------------------------------------------------------------------------


def test_duplicate_document_upload_returns_conflict(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, token = register_and_login(
        test_client,
        email="upload-duplicate@example.com",
    )
    workspace = create_workspace(test_client, token)

    pdf_content = b"%PDF-1.4\nDuplicate detection test\n"

    first_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        content=pdf_content,
    )

    assert first_response.status_code == 201

    second_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
        content=pdf_content,
    )

    assert second_response.status_code == 409

    documents = (
        db_session.query(Document)
        .filter(Document.workspace_id == workspace["id"])
        .all()
    )

    assert len(documents) == 1
    assert len(list(document_storage.glob("*.pdf"))) == 1
    outbox_events = db_session.scalars(
        select(OutboxEvent).where(
            OutboxEvent.aggregate_type == "document",
            OutboxEvent.aggregate_id == documents[0].id,
        )
    ).all()

    assert len(outbox_events) == 1
    assert outbox_events[0].event_type == "document.process"

    activity_events = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.uploaded",
            ActivityEvent.resource_id == documents[0].id,
        )
    ).all()

    assert len(activity_events) == 1


def test_same_document_can_be_uploaded_to_different_workspaces(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, token = register_and_login(
        test_client,
        email="upload-cross-workspace@example.com",
    )

    first_workspace = create_workspace(test_client, token)
    second_workspace = create_workspace(test_client, token)

    pdf_content = b"%PDF-1.4\nWorkspace-scoped duplicate test\n"

    first_response = upload_pdf(
        test_client,
        workspace_id=first_workspace["id"],
        token=token,
        content=pdf_content,
    )

    second_response = upload_pdf(
        test_client,
        workspace_id=second_workspace["id"],
        token=token,
        content=pdf_content,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_document = db_session.get(
        Document,
        first_response.json()["id"],
    )
    second_document = db_session.get(
        Document,
        second_response.json()["id"],
    )

    assert first_document is not None
    assert second_document is not None

    assert first_document.sha256 == second_document.sha256
    assert first_document.workspace_id != second_document.workspace_id

    assert len(list(document_storage.glob("*.pdf"))) == 2


# ---------------------------------------------------------------------------
# Document listing
# ---------------------------------------------------------------------------


def test_workspace_member_can_list_documents(
    test_client: TestClient,
    document_storage: Path,
):
    _, token = register_and_login(
        test_client,
        email="document-list@example.com",
    )
    workspace = create_workspace(test_client, token)

    for index in range(3):
        response = upload_pdf(
            test_client,
            workspace_id=workspace["id"],
            token=token,
            content=f"%PDF-1.4\nDocument {index}\n".encode(),
        )
        assert response.status_code == 201

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/documents",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert len(data["items"]) == 3

    for item in data["items"]:
        assert item["workspace_id"] == workspace["id"]
        assert "storage_key" not in item


def test_document_listing_supports_pagination(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-pagination@example.com",
    )
    workspace = create_workspace(test_client, token)

    for index in range(3):
        response = upload_pdf(
            test_client,
            workspace_id=workspace["id"],
            token=token,
            content=f"%PDF-1.4\nPagination {index}\n".encode(),
        )
        assert response.status_code == 201

    first_page = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/documents",
        params={"page": 1, "page_size": 2},
        headers=auth_headers(token),
    )

    second_page = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/documents",
        params={"page": 2, "page_size": 2},
        headers=auth_headers(token),
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_data = first_page.json()
    second_data = second_page.json()

    assert first_data["total"] == 3
    assert len(first_data["items"]) == 2
    assert len(second_data["items"]) == 1

    first_ids = {item["id"] for item in first_data["items"]}
    second_ids = {item["id"] for item in second_data["items"]}

    assert first_ids.isdisjoint(second_ids)


def test_document_listing_rejects_invalid_pagination(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-invalid-pagination@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/documents",
        params={"page": 0, "page_size": 101},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_non_member_cannot_list_workspace_documents(
    test_client: TestClient,
):
    _, owner_token = register_and_login(
        test_client,
        email="document-list-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="document-list-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/documents",
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Document detail
# ---------------------------------------------------------------------------


def test_workspace_member_can_get_document_details(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-detail@example.com",
    )
    workspace = create_workspace(test_client, token)

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = test_client.get(
        document_url(workspace["id"], document_id),
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == document_id
    assert data["workspace_id"] == workspace["id"]
    assert data["original_filename"] == "research-paper.pdf"
    assert "storage_key" not in data


def test_document_detail_cannot_cross_workspace_boundaries(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-detail-isolation@example.com",
    )

    first_workspace = create_workspace(test_client, token)
    second_workspace = create_workspace(test_client, token)

    upload_response = upload_pdf(
        test_client,
        workspace_id=first_workspace["id"],
        token=token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = test_client.get(
        document_url(second_workspace["id"], document_id),
        headers=auth_headers(token),
    )

    assert response.status_code == 404


def test_document_detail_returns_404_for_unknown_document(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-detail-missing@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        document_url(workspace["id"], str(uuid4())),
        headers=auth_headers(token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Document deletion authorization
# ---------------------------------------------------------------------------


def test_document_owner_can_delete_any_workspace_document(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="document-delete-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="document-delete-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=member_token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]
    document = db_session.get(Document, document_id)

    assert document is not None
    storage_key = document.storage_key

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == document_id

    assert db_session.get(Document, document_id) is None
    assert not (document_storage / storage_key).exists()
    assert not list(document_storage.glob(".delete-*.tmp"))

    activity_events = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.deleted",
            ActivityEvent.resource_id == document_id,
        )
    ).all()

    assert len(activity_events) == 1
    assert str(activity_events[0].actor_id) == owner["id"]
    assert activity_events[0].resource_type == "document"
    assert activity_events[0].event_metadata == {}


def test_regular_member_can_delete_own_document(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, owner_token = register_and_login(
        test_client,
        email="document-self-delete-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="document-self-delete-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=member_token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200
    assert db_session.get(Document, document_id) is None
    assert not list(document_storage.glob("*.pdf"))


def test_regular_member_cannot_delete_another_members_document(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, owner_token = register_and_login(
        test_client,
        email="document-delete-permission-owner@example.com",
    )
    uploader, uploader_token = register_and_login(
        test_client,
        email="document-delete-uploader@example.com",
    )
    other_member, other_token = register_and_login(
        test_client,
        email="document-delete-other-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=uploader["id"],
    )
    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=other_member["id"],
    )

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=uploader_token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]
    document = db_session.get(Document, document_id)

    assert document is not None
    original_storage_key = document.storage_key

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(other_token),
    )

    assert response.status_code == 403

    assert db_session.get(Document, document_id) is not None
    assert (document_storage / original_storage_key).is_file()


def test_admin_can_delete_another_members_document(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, owner_token = register_and_login(
        test_client,
        email="document-admin-delete-owner@example.com",
    )
    uploader, uploader_token = register_and_login(
        test_client,
        email="document-admin-delete-uploader@example.com",
    )
    admin, admin_token = register_and_login(
        test_client,
        email="document-admin-delete-admin@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=uploader["id"],
    )
    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=admin["id"],
        role="admin",
    )

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=uploader_token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert db_session.get(Document, document_id) is None
    assert not list(document_storage.glob("*.pdf"))


def test_non_member_cannot_delete_workspace_document(
    test_client: TestClient,
):
    _, owner_token = register_and_login(
        test_client,
        email="document-delete-isolation-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="document-delete-isolation-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=owner_token,
    )
    assert upload_response.status_code == 201

    response = test_client.delete(
        document_url(workspace["id"], upload_response.json()["id"]),
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_delete_returns_404_for_unknown_document(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="document-delete-missing@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.delete(
        document_url(workspace["id"], str(uuid4())),
        headers=auth_headers(token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Database cascade and filesystem recovery
# ---------------------------------------------------------------------------


def test_document_deletion_cascades_to_chunks(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
):
    _, token = register_and_login(
        test_client,
        email="document-chunk-cascade@example.com",
    )
    workspace = create_workspace(test_client, token)

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]
    document = db_session.get(Document, document_id)

    assert document is not None

    chunk = DocumentChunk(
        document_id=document.id,
        workspace_id=document.workspace_id,
        chunk_index=0,
        content="AURA AI document processing test chunk.",
        token_count=8,
    )

    db_session.add(chunk)
    db_session.flush()

    chunk_id = chunk.id

    chunk_count = db_session.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.document_id == document.id,
        )
    )
    assert chunk_count == 1

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert db_session.scalar(
        select(func.count(Document.id)).where(
            Document.id == document_id,
        )
    ) == 0

    assert db_session.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.id == chunk_id,
        )
    ) == 0


def test_database_failure_restores_quarantined_document(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    from sqlalchemy.orm import Session as SQLAlchemySession

    _, token = register_and_login(
        test_client,
        email="document-delete-rollback@example.com",
    )
    workspace = create_workspace(test_client, token)

    upload_response = upload_pdf(
        test_client,
        workspace_id=workspace["id"],
        token=token,
    )
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]
    document = db_session.get(Document, document_id)

    assert document is not None

    storage_key = document.storage_key
    original_path = document_storage / storage_key
    original_content = original_path.read_bytes()

    def fail_commit(self: SQLAlchemySession) -> None:
        raise RuntimeError("Simulated database commit failure.")

    monkeypatch.setattr(SQLAlchemySession, "commit", fail_commit)

    response = test_client.delete(
        document_url(workspace["id"], document_id),
        headers=auth_headers(token),
    )

    assert response.status_code == 500

    # The database record must remain after the failed transaction.
    assert db_session.get(Document, document_id) is not None

    # The quarantined file must be restored to its original path.
    assert original_path.is_file()
    assert original_path.read_bytes() == original_content

    # No temporary quarantine file should remain after restoration.
    assert not list(document_storage.glob(".delete-*.tmp"))

    # The original upload event remains, but the failed deletion event
    # must have been rolled back with the database transaction.
    uploaded_count = db_session.scalar(
        select(func.count(ActivityEvent.id)).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.uploaded",
            ActivityEvent.resource_id == document_id,
        )
    )
    deleted_count = db_session.scalar(
        select(func.count(ActivityEvent.id)).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.deleted",
            ActivityEvent.resource_id == document_id,
        )
    )

    assert uploaded_count == 1
    assert deleted_count == 0


def test_upload_database_failure_rolls_back_document_and_outbox(
    test_client: TestClient,
    document_storage: Path,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    from sqlalchemy.orm import Session as SQLAlchemySession

    _, token = register_and_login(
        test_client,
        email="document-upload-rollback@example.com",
    )
    workspace = create_workspace(test_client, token)

    def fail_commit(self: SQLAlchemySession) -> None:
        raise RuntimeError("Simulated database commit failure.")

    # Simulate a failure specifically during document upload persistence.
    monkeypatch.setattr(SQLAlchemySession, "commit", fail_commit)

    with pytest.raises(
        RuntimeError,
        match="Simulated database commit failure",
    ):
        upload_pdf(
            test_client,
            workspace_id=workspace["id"],
            token=token,
        )

    # Neither the document nor its outbox event should persist.
    document_count = db_session.scalar(
        select(func.count(Document.id)).where(
            Document.workspace_id == workspace["id"],
        )
    )
    assert document_count == 0

    outbox_count = db_session.scalar(
        select(func.count(OutboxEvent.id))
    )
    assert outbox_count == 0

    activity_count = db_session.scalar(
        select(func.count(ActivityEvent.id)).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "document.uploaded",
        )
    )
    assert activity_count == 0

    # The uploaded PDF must be removed after the failed transaction.
    assert list(document_storage.iterdir()) == []
