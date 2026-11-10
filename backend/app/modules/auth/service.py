from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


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
