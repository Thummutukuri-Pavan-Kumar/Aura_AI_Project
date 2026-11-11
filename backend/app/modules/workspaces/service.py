import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember

logger = logging.getLogger(__name__)


def create_workspace(
    db: Session,
    *,
    name: str,
    owner: User,
) -> Workspace:
    """Create a workspace and its owner membership atomically."""

    workspace = Workspace(
        name=name,
        owner_id=owner.id,
    )

    try:
        db.add(workspace)
        db.flush()

        membership = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=owner.id,
            role="owner",
        )
        db.add(membership)

        db.commit()
        db.refresh(workspace)

        logger.info(
            "Workspace created: workspace_id=%s owner_id=%s",
            workspace.id,
            owner.id,
        )
        return workspace

    except Exception:
        db.rollback()
        logger.exception("Workspace creation failed.")
        raise


def list_user_workspaces(
    db: Session,
    *,
    user_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Workspace], int]:
    """Return workspaces where the user has a membership."""

    statement = (
        select(Workspace)
        .join(
            WorkspaceMember,
            WorkspaceMember.workspace_id == Workspace.id,
        )
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    count_statement = (
        select(func.count())
        .select_from(WorkspaceMember)
        .where(WorkspaceMember.user_id == user_id)
    )

    workspaces = list(db.scalars(statement).all())
    total = db.scalar(count_statement) or 0

    return workspaces, total


def get_workspace(
    db: Session,
    *,
    workspace_id: UUID,
) -> Workspace | None:
    """Retrieve a workspace by its identifier."""

    return db.get(Workspace, workspace_id)


def update_workspace(
    db: Session,
    *,
    workspace: Workspace,
    name: str,
) -> Workspace:
    """Update workspace information."""

    try:
        workspace.name = name
        db.commit()
        db.refresh(workspace)

        logger.info(
            "Workspace updated: workspace_id=%s",
            workspace.id,
        )
        return workspace

    except Exception:
        db.rollback()
        logger.exception(
            "Workspace update failed: workspace_id=%s",
            workspace.id,
        )
        raise


def list_workspace_members(
    db: Session,
    *,
    workspace_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[WorkspaceMember], int]:
    """Return a paginated list of workspace memberships with their users."""

    statement = (
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(
            WorkspaceMember.joined_at.asc(),
            WorkspaceMember.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    )

    count_statement = (
        select(func.count())
        .select_from(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
    )

    members = list(db.scalars(statement).all())
    total = db.scalar(count_statement) or 0

    return members, total


class WorkspaceUserNotFoundError(Exception):
    """Raised when an existing active user cannot be found."""


class WorkspaceMemberAlreadyExistsError(Exception):
    """Raised when a user is already a workspace member."""


def add_workspace_member(
    db: Session,
    *,
    workspace_id: UUID,
    email: str,
) -> WorkspaceMember:
    """Add an existing active user to a workspace as a member."""

    normalized_email = email.strip().lower()

    try:
        user = db.scalar(
            select(User).where(
                User.email == normalized_email,
                User.is_active.is_(True),
            )
        )

        if user is None:
            raise WorkspaceUserNotFoundError(
                "No active user found with this email address."
            )

        existing_membership = db.scalar(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user.id,
            )
        )

        if existing_membership is not None:
            raise WorkspaceMemberAlreadyExistsError(
                "This user is already a workspace member."
            )

        membership = WorkspaceMember(
            workspace_id=workspace_id,
            user_id=user.id,
            role="member",
        )
        membership.user = user

        db.add(membership)
        db.commit()
        db.refresh(membership)

        logger.info(
            "Workspace member added: workspace_id=%s user_id=%s",
            workspace_id,
            user.id,
        )

        return membership

    except (WorkspaceUserNotFoundError, WorkspaceMemberAlreadyExistsError):
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        original_error = getattr(exc, "orig", None)
        diagnostic = getattr(original_error, "diag", None)
        constraint_name = getattr(diagnostic, "constraint_name", None)

        if constraint_name == "uq_workspace_member_user":
            logger.warning(
                "Duplicate workspace membership rejected: workspace_id=%s",
                workspace_id,
            )
            raise WorkspaceMemberAlreadyExistsError(
                "This user is already a workspace member."
            ) from exc

        logger.exception(
            "Workspace membership integrity error: workspace_id=%s",
            workspace_id,
        )
        raise

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to add workspace member: workspace_id=%s",
            workspace_id,
        )
        raise
