from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.jwt import (
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
)


def test_create_and_decode_valid_access_token():
    """Verify that a valid access token can be created and decoded."""

    token = create_access_token("test-user-123")
    payload = decode_access_token(token)

    assert payload["sub"] == "test-user-123"
    assert payload["type"] == "access"
    assert "iat" in payload
    assert "exp" in payload


def test_decode_rejects_invalid_signature():
    """Verify that tokens signed with another secret are rejected."""

    payload = {
        "sub": "test-user-123",
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(minutes=15),
        "type": "access",
    }

    token = jwt.encode(
        payload,
        "a-different-secret-that-is-long-enough-123456",
        algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token)


def test_decode_rejects_expired_token():
    """Verify that expired access tokens are rejected."""

    now = datetime.now(UTC)

    payload = {
        "sub": "test-user-123",
        "iat": now - timedelta(hours=2),
        "exp": now - timedelta(hours=1),
        "type": "access",
    }

    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token)


def test_decode_rejects_missing_required_claim():
    """Verify that tokens without required claims are rejected."""

    payload = {
        "sub": "test-user-123",
        "iat": datetime.now(UTC),
        "type": "access",
    }

    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token)


def test_decode_rejects_wrong_token_type():
    """Verify that non-access tokens cannot be used as access tokens."""

    payload = {
        "sub": "test-user-123",
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(minutes=15),
        "type": "refresh",
    }

    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token)


def test_create_token_rejects_empty_subject():
    """Verify that an empty token subject is rejected."""

    with pytest.raises(ValueError):
        create_access_token("   ")


def test_create_token_rejects_weak_signing_secret(monkeypatch):
    """Verify that weak JWT signing secrets are rejected."""

    monkeypatch.setattr(
        settings,
        "jwt_secret_key",
        "short-secret",
    )

    with pytest.raises(RuntimeError):
        create_access_token("test-user-123")


def test_create_token_rejects_unsupported_algorithm(monkeypatch):
    """Verify that unsupported signing algorithms are rejected."""

    monkeypatch.setattr(
        settings,
        "jwt_algorithm",
        "HS512",
    )

    with pytest.raises(RuntimeError):
        create_access_token("test-user-123")
