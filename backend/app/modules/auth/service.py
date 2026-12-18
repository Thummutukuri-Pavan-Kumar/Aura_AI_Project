
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.modules.auth.models import OAuthIdentity
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember

_DUMMY_PASSWORD_HASH = hash_password(
    "AURA_AI_DUMMY_PASSWORD_FOR_TIMING_PROTECTION"
)


class UserAlreadyExistsError(Exception):
    """Raised when a registration email already exists."""
class GoogleAccountLinkRequiredError(Exception):
    """Raised when an email already belongs to another AURA account."""


class InactiveGoogleUserError(Exception):
    """Raised when a Google identity belongs to an inactive user."""

def register_user(
    db: Session,
    email: str,
    hashed_password: str,
) -> tuple[User, Workspace]:
    """Create a user, personal workspace, and owner membership."""

    try:
        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user is not None:
            raise UserAlreadyExistsError(
                "An account with this email already exists."
            )

        user = User(
            email=email,
            hashed_password=hashed_password,
        )

        db.add(user)
        db.flush()

        workspace = Workspace(
            name="Personal Workspace",
            owner_id=user.id,
        )

        db.add(workspace)
        db.flush()

        membership = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user.id,
            role="owner",
        )

        db.add(membership)
        db.flush()

        db.commit()

        return user, workspace

    except Exception:
        db.rollback()
        raise


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    """Authenticate a user using their email and password."""

    user = db.scalar(
        select(User).where(User.email == email)
    )

    # Unknown users and passwordless accounts both use the dummy hash.
    # This avoids revealing whether an email belongs to a Google account.
    if user is None or user.hashed_password is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return None

    if not verify_password(password, user.hashed_password):
        return None

    if not user.is_active:
        return None

    return user

def authenticate_google_user(
    db: Session,
    subject: str,
    email: str,
) -> User:
    """
    Authenticate an existing Google identity or create a new AURA account.

    Account, workspace, membership, and OAuth identity creation happen
    in one database transaction.
    """

    identity = db.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider == "google",
            OAuthIdentity.provider_user_id == subject,
        )
    )

    if identity is not None:
        user = db.get(User, identity.user_id)

        if user is None or not user.is_active:
            raise InactiveGoogleUserError(
                "This account is inactive."
            )

        return user

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user is not None:
        raise GoogleAccountLinkRequiredError(
            "An account with this email already exists. "
            "Sign in using your existing method before linking Google."
        )

    try:
        user = User(
            email=email,
            hashed_password=None,
        )

        db.add(user)
        db.flush()

        workspace = Workspace(
            name="Personal Workspace",
            owner_id=user.id,
        )

        db.add(workspace)
        db.flush()

        membership = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user.id,
            role="owner",
        )

        oauth_identity = OAuthIdentity(
            user_id=user.id,
            provider="google",
            provider_user_id=subject,
            email=email,
        )

        db.add_all([membership, oauth_identity])
        db.commit()

        return user

    except IntegrityError as exc:
        db.rollback()

        # Another request may have registered this Google identity
        # concurrently. Reuse the winning account if it now exists.
        identity = db.scalar(
            select(OAuthIdentity).where(
                OAuthIdentity.provider == "google",
                OAuthIdentity.provider_user_id == subject,
            )
        )

        if identity is not None:
            user = db.get(User, identity.user_id)

            if user is None or not user.is_active:
                raise InactiveGoogleUserError(
                    "This account is inactive."
                ) from exc

            return user

        # A different Google identity may have claimed the email first.
        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user is not None:
            raise GoogleAccountLinkRequiredError(
                "An account with this email already exists. "
                "Sign in using your existing method before linking Google."
            ) from exc

        # An unrelated integrity violation must not be hidden.
        raise