from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.jwt import create_access_token
from app.core.security import hash_password
from app.modules.users.models import User


def _create_user(
    db_session: Session,
    email: str,
    is_active: bool = True,
) -> User:
    """Create a user for protected endpoint tests."""

    user = User(
        email=email,
        hashed_password=hash_password("SecureTestPassword@2026"),
        is_active=is_active,
    )

    db_session.add(user)
    db_session.flush()

    return user


def _authorization_header(token: str) -> dict[str, str]:
    """Build a Bearer authorization header."""

    return {"Authorization": f"Bearer {token}"}


def test_get_current_user_returns_authenticated_profile(
    test_client,
    db_session,
):
    """Verify an authenticated user can access their profile."""

    user = _create_user(
        db_session,
        "profile@example.com",
    )

    token = create_access_token(str(user.id))

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header(token),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["id"] == str(user.id)
    assert body["email"] == user.email
    assert body["is_active"] is True
    assert "created_at" in body
    assert "hashed_password" not in body
    assert "password" not in body


def test_get_current_user_rejects_missing_token(test_client):
    """Verify requests without a token are rejected."""

    response = test_client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_get_current_user_rejects_invalid_token(test_client):
    """Verify invalid JWT signatures are rejected."""

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header("invalid.jwt.token"),
    )

    assert response.status_code == 401


def test_get_current_user_rejects_expired_token(
    test_client,
    db_session,
):
    """Verify expired JWTs cannot access protected endpoints."""

    user = _create_user(
        db_session,
        "expired@example.com",
    )

    now = datetime.now(UTC)

    expired_token = jwt.encode(
        {
            "sub": str(user.id),
            "iat": now - timedelta(minutes=10),
            "exp": now - timedelta(minutes=5),
            "type": "access",
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header(expired_token),
    )

    assert response.status_code == 401


def test_get_current_user_rejects_malformed_user_id(test_client):
    """Verify JWTs with malformed UUID subjects are rejected."""

    token = create_access_token("not-a-valid-uuid")

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header(token),
    )

    assert response.status_code == 401


def test_get_current_user_rejects_nonexistent_user(test_client):
    """Verify tokens for nonexistent users are rejected."""

    token = create_access_token(str(uuid4()))

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header(token),
    )

    assert response.status_code == 401


def test_get_current_user_rejects_inactive_user(
    test_client,
    db_session,
):
    """Verify inactive users cannot access protected endpoints."""

    user = _create_user(
        db_session,
        "inactive-profile@example.com",
        is_active=False,
    )

    token = create_access_token(str(user.id))

    response = test_client.get(
        "/api/v1/auth/me",
        headers=_authorization_header(token),
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "authorization",
    [
        "Basic some-credentials",
        "Token some-credentials",
    ],
)
def test_get_current_user_rejects_wrong_authentication_scheme(
    test_client,
    authorization,
):
    """Verify non-Bearer authentication schemes are rejected."""

    response = test_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": authorization},
    )

    assert response.status_code == 401
