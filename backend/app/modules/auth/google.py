
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app.core.config import settings


class GoogleTokenVerificationError(Exception):
    """Raised when a Google ID token cannot be trusted."""


class GoogleAuthenticationNotConfiguredError(Exception):
    """Raised when Google authentication is not configured."""


def verify_google_credential(
    credential: str,
) -> tuple[str, str]:
    """Verify a Google ID token and return its subject and email."""

    client_id = settings.google_client_id.strip()

    if not client_id:
        raise GoogleAuthenticationNotConfiguredError(
            "Google sign-in is not configured."
        )

    try:
        claims = id_token.verify_oauth2_token(
            credential,
            Request(),
            client_id,
        )
    except (ValueError, GoogleAuthError) as exc:
        raise GoogleTokenVerificationError(
            "Invalid Google credential."
        ) from exc

    if claims.get("iss") not in {
        "accounts.google.com",
        "https://accounts.google.com",
    }:
        raise GoogleTokenVerificationError(
            "Invalid Google token issuer."
        )

    subject = claims.get("sub")
    email = claims.get("email")

    if not isinstance(subject, str) or not subject.strip():
        raise GoogleTokenVerificationError(
            "Google account identifier is missing."
        )

    if not isinstance(email, str) or not email.strip():
        raise GoogleTokenVerificationError(
            "Google account email is missing."
        )

    if claims.get("email_verified") is not True:
        raise GoogleTokenVerificationError(
            "Google email address is not verified."
        )

    return subject.strip(), email.strip().lower()
