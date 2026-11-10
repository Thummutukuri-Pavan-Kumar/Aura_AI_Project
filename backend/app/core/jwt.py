from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings


class InvalidAccessTokenError(Exception):
    """Raised when an access token is invalid or expired."""


def _get_signing_secret() -> str:
    """Validate and return the JWT signing secret."""

    secret = settings.jwt_secret_key

    if not secret or len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes.")

    if settings.jwt_algorithm != "HS256":
        raise RuntimeError("Only HS256 is supported by the current JWT implementation.")

    return secret


def create_access_token(subject: str) -> str:
    """Create a signed JWT access token for a user."""

    if not subject.strip():
        raise ValueError("Token subject cannot be empty.")

    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(
        payload,
        _get_signing_secret(),
        algorithm="HS256",
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify and decode a JWT access token."""

    try:
        payload = jwt.decode(
            token,
            _get_signing_secret(),
            algorithms=["HS256"],
            options={
                "require": ["sub", "iat", "exp", "type"],
            },
        )

        if not isinstance(payload, dict):
            raise InvalidAccessTokenError("Invalid access token payload.")

        if not isinstance(payload.get("sub"), str):
            raise InvalidAccessTokenError("Invalid access token subject.")

        if not payload["sub"].strip():
            raise InvalidAccessTokenError("Invalid access token subject.")

        if payload.get("type") != "access":
            raise InvalidAccessTokenError("Invalid token type.")

        return payload

    except InvalidTokenError as exc:
        raise InvalidAccessTokenError("Access token is invalid or expired.") from exc
