from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.jwt import decode_access_token
from app.core.security import hash_password
from app.modules.users.models import User


def _create_user(
    db_session: Session,
    email: str,
    password: str,
    is_active: bool = True,
) -> User:
    """Create a user for authentication tests."""

    user = User(
        email=email,
        hashed_password=hash_password(password),
        is_active=is_active,
    )

    db_session.add(user)
    db_session.flush()

    return user


def test_login_returns_access_token_for_valid_credentials(
    test_client,
    db_session,
):
    """Verify successful login returns a valid JWT."""

    password = "SecureTestPassword@2026"

    user = _create_user(
        db_session,
        "login@example.com",
        password,
    )

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@example.com",
            "password": password,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert set(body) == {
        "access_token",
        "token_type",
        "expires_in",
    }

    assert body["token_type"] == "bearer"
    assert body["expires_in"] == (settings.access_token_expire_minutes * 60)
    assert "hashed_password" not in body

    payload = decode_access_token(body["access_token"])

    assert payload["sub"] == str(user.id)
    assert payload["type"] == "access"


def test_login_rejects_incorrect_password(
    test_client,
    db_session,
):
    """Verify incorrect passwords are rejected."""

    _create_user(
        db_session,
        "wrong-password@example.com",
        "CorrectPassword@2026",
    )

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "wrong-password@example.com",
            "password": "IncorrectPassword@2026",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == ("Invalid email or password.")


def test_login_rejects_unknown_email(test_client):
    """Verify unknown email addresses are rejected."""

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "SomePassword@2026",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == ("Invalid email or password.")


def test_login_rejects_inactive_user(
    test_client,
    db_session,
):
    """Verify inactive users cannot authenticate."""

    password = "SecureTestPassword@2026"

    _create_user(
        db_session,
        "inactive@example.com",
        password,
        is_active=False,
    )

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "inactive@example.com",
            "password": password,
        },
    )

    assert response.status_code == 401


def test_login_rejects_invalid_email(test_client):
    """Verify invalid email addresses fail validation."""

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "not-an-email",
            "password": "SecureTestPassword@2026",
        },
    )

    assert response.status_code == 422


def test_login_rejects_empty_password(test_client):
    """Verify empty passwords fail request validation."""

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@example.com",
            "password": "",
        },
    )

    assert response.status_code == 422


def test_login_normalizes_email(
    test_client,
    db_session,
):
    """Verify email normalization works during login."""

    password = "SecureTestPassword@2026"

    _create_user(
        db_session,
        "normalized@example.com",
        password,
    )

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "NORMALIZED@EXAMPLE.COM",
            "password": password,
        },
    )

    assert response.status_code == 200

def test_login_rejects_passwordless_google_user(
    test_client,
    db_session,
):
    """Verify Google-only users cannot log in with a password."""

    user = User(
        email="google-only@example.com",
        hashed_password=None,
    )

    db_session.add(user)
    db_session.flush()

    response = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "google-only@example.com",
            "password": "SomePassword@2026",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."
