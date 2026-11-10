from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.modules.auth.service import register_user
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


def test_registration_creates_user_workspace_and_owner_membership(
    test_client,
    db_session: Session,
):
    """Verify that registration creates all required records."""

    response = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "  AURA.USER@EXAMPLE.COM  ",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["user"]["email"] == "aura.user@example.com"
    assert data["workspace"]["name"] == "Personal Workspace"

    assert "hashed_password" not in data["user"]
    assert "password" not in data["user"]

    user = db_session.get(User, data["user"]["id"])

    assert user is not None
    assert user.email == "aura.user@example.com"
    assert user.hashed_password != "SecurePassword123!"
    assert verify_password(
        "SecurePassword123!",
        user.hashed_password,
    )

    workspace = db_session.get(
        Workspace,
        data["workspace"]["id"],
    )

    assert workspace is not None
    assert workspace.owner_id == user.id

    membership = db_session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace.id,
            WorkspaceMember.user_id == user.id,
        )
    )

    assert membership is not None
    assert membership.role == "owner"


def test_registration_rejects_duplicate_email(test_client):
    """Verify that duplicate email addresses are rejected."""

    payload = {
        "email": "duplicate@example.com",
        "password": "SecurePassword123!",
    }

    first_response = test_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    second_response = test_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert "already exists" in second_response.json()["detail"]


def test_registration_rejects_invalid_email(test_client):
    """Verify email format validation."""

    response = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 422


def test_registration_rejects_short_password(test_client):
    """Verify minimum password length validation."""

    response = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "short@example.com",
            "password": "Short123!",
        },
    )

    assert response.status_code == 422


def test_registration_rolls_back_when_commit_fails(
    db_session: Session,
    monkeypatch,
):
    """Verify that a failed commit leaves no registration records."""

    def fail_commit():
        raise RuntimeError("Simulated commit failure.")

    monkeypatch.setattr(db_session, "commit", fail_commit)

    try:
        register_user(
            db=db_session,
            email="rollback@example.com",
            hashed_password="test-hash",
        )
    except RuntimeError as exc:
        assert str(exc) == "Simulated commit failure."
    else:
        raise AssertionError("Expected the simulated commit failure.")

    assert (
        db_session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.email == "rollback@example.com")
        )
        == 0
    )

    assert db_session.scalar(select(func.count()).select_from(Workspace)) == 0

    assert db_session.scalar(select(func.count()).select_from(WorkspaceMember)) == 0
