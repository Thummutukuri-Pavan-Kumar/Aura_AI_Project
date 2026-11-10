from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember

_DUMMY_PASSWORD_HASH = hash_password("AURA_AI_DUMMY_PASSWORD_FOR_TIMING_PROTECTION")


class UserAlreadyExistsError(Exception):
    """Raised when a registration email already exists."""


def register_user(
    db: Session,
    email: str,
    hashed_password: str,
) -> tuple[User, Workspace]:
    """Create a user, personal workspace, and owner membership."""

    try:
        existing_user = db.scalar(select(User).where(User.email == email))

        if existing_user is not None:
            raise UserAlreadyExistsError("An account with this email already exists.")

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

    user = db.scalar(select(User).where(User.email == email))

    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return None

    if not verify_password(password, user.hashed_password):
        return None

    if not user.is_active:
        return None

    return user
