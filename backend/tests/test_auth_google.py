
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.jwt import decode_access_token
from app.modules.auth.models import OAuthIdentity
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


def _mock_google_verification(
    monkeypatch,
    subject: str,
    email: str,
):
    """Replace external Google verification with deterministic test data."""

    monkeypatch.setattr(
        "app.modules.auth.router.verify_google_credential",
        lambda credential: (subject, email),
    )


def test_google_login_creates_new_user_and_workspace(
    test_client,
    db_session: Session,
    monkeypatch,
):
    """Verify a new Google user receives an AURA account and JWT."""

    _mock_google_verification(
        monkeypatch,
        "google-sub-001",
        "google-new@example.com",
    )

    response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "mock-google-token"},
    )

    assert response.status_code == 200

    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60

    token_payload = decode_access_token(body["access_token"])

    user = db_session.scalar(
        select(User).where(User.email == "google-new@example.com")
    )

    assert user is not None
    assert user.hashed_password is None
    assert token_payload["sub"] == str(user.id)

    workspace = db_session.scalar(
        select(Workspace).where(Workspace.owner_id == user.id)
    )

    assert workspace is not None
    assert workspace.name == "Personal Workspace"

    membership = db_session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == user.id,
            WorkspaceMember.workspace_id == workspace.id,
        )
    )

    assert membership is not None
    assert membership.role == "owner"

    identity = db_session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider == "google",
            OAuthIdentity.provider_user_id == "google-sub-001",
        )
    )

    assert identity is not None
    assert identity.user_id == user.id


def test_google_login_reuses_existing_identity(
    test_client,
    db_session: Session,
    monkeypatch,
):
    """Verify repeated Google login does not create duplicate accounts."""

    _mock_google_verification(
        monkeypatch,
        "google-sub-002",
        "existing-google@example.com",
    )

    first_response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "first-token"},
    )

    second_response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "second-token"},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_user_id = decode_access_token(
        first_response.json()["access_token"]
    )["sub"]

    second_user_id = decode_access_token(
        second_response.json()["access_token"]
    )["sub"]

    assert first_user_id == second_user_id

    assert len(
        db_session.scalars(select(User)).all()
    ) == 1

    assert len(
        db_session.scalars(select(Workspace)).all()
    ) == 1

    assert len(
        db_session.scalars(select(OAuthIdentity)).all()
    ) == 1


def test_google_login_rejects_existing_password_account(
    test_client,
    db_session: Session,
    monkeypatch,
):
    """Verify Google login never silently links an existing account."""

    user = User(
        email="password-account@example.com",
        hashed_password="existing-password-hash",
    )

    db_session.add(user)
    db_session.flush()

    _mock_google_verification(
        monkeypatch,
        "google-sub-003",
        "password-account@example.com",
    )

    response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "mock-google-token"},
    )

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]

    assert db_session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider_user_id == "google-sub-003"
        )
    ) is None

    assert db_session.scalar(
        select(Workspace).where(Workspace.owner_id == user.id)
    ) is None


def test_google_login_rejects_inactive_user(
    test_client,
    db_session: Session,
    monkeypatch,
):
    """Verify an inactive Google account cannot authenticate."""

    user = User(
        email="inactive-google@example.com",
        hashed_password=None,
        is_active=False,
    )

    db_session.add(user)
    db_session.flush()

    identity = OAuthIdentity(
        user_id=user.id,
        provider="google",
        provider_user_id="google-sub-004",
        email=user.email,
    )

    db_session.add(identity)
    db_session.flush()

    _mock_google_verification(
        monkeypatch,
        "google-sub-004",
        user.email,
    )

    response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "mock-google-token"},
    )

    assert response.status_code == 403


def test_google_login_rejects_invalid_credential(
    test_client,
    monkeypatch,
):
    """Verify invalid Google credentials return HTTP 401."""

    from app.modules.auth.google import GoogleTokenVerificationError

    def reject_credential(credential: str):
        raise GoogleTokenVerificationError("Invalid token.")

    monkeypatch.setattr(
        "app.modules.auth.router.verify_google_credential",
        reject_credential,
    )

    response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "invalid-token"},
    )

    assert response.status_code == 401


def test_google_login_returns_service_unavailable_when_unconfigured(
    test_client,
    monkeypatch,
):
    """Verify missing Google configuration is handled safely."""

    from app.modules.auth.google import (
        GoogleAuthenticationNotConfiguredError,
    )

    def reject_unconfigured(credential: str):
        raise GoogleAuthenticationNotConfiguredError(
            "Google sign-in is not configured."
        )

    monkeypatch.setattr(
        "app.modules.auth.router.verify_google_credential",
        reject_unconfigured,
    )

    response = test_client.post(
        "/api/v1/auth/google",
        json={"credential": "mock-token"},
    )

    assert response.status_code == 503
