import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Workspace operations
# ---------------------------------------------------------------------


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


# ---------------------------------------------------------------------
# Workspace member queries
# ---------------------------------------------------------------------


def list_workspace_members(
    db: Session,
    *,
    workspace_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[WorkspaceMember], int]:
    """Return paginated workspace memberships with their users."""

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


# ---------------------------------------------------------------------
# Workspace domain exceptions
# ---------------------------------------------------------------------


class WorkspaceUserNotFoundError(Exception):
    """Raised when an existing active user cannot be found."""


class WorkspaceMemberAlreadyExistsError(Exception):
    """Raised when a user is already a workspace member."""


class WorkspaceMemberNotFoundError(Exception):
    """Raised when a target workspace or membership does not exist."""


class WorkspaceOwnerModificationError(Exception):
    """Raised when an operation attempts to modify the workspace owner."""


class WorkspaceMemberPermissionError(Exception):
    """Raised when the actor lacks permission for an operation."""


# ---------------------------------------------------------------------
# Internal membership helpers
# ---------------------------------------------------------------------


def _lock_workspace(
    db: Session,
    *,
    workspace_id: UUID,
) -> Workspace | None:
    """
    Lock a workspace row before changing its memberships.

    PostgreSQL SELECT FOR UPDATE serializes membership mutations
    that follow this same locking strategy.
    """

    statement = select(Workspace).where(Workspace.id == workspace_id).with_for_update()

    return db.scalar(statement)


def _get_actor_membership(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
) -> WorkspaceMember | None:
    """Retrieve the acting user's current workspace membership."""

    statement = select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == actor_id,
    )

    return db.scalar(statement)


# ---------------------------------------------------------------------
# Add workspace member
# ---------------------------------------------------------------------


def add_workspace_member(
    db: Session,
    *,
    workspace_id: UUID,
    email: str,
) -> WorkspaceMember:
    """Add an existing active user to a workspace as a member."""

    normalized_email = email.strip().lower()

    try:
        # Lock the workspace before modifying its memberships.
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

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

    except (
        WorkspaceMemberNotFoundError,
        WorkspaceUserNotFoundError,
        WorkspaceMemberAlreadyExistsError,
    ):
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        original_error = getattr(exc, "orig", None)
        diagnostic = getattr(original_error, "diag", None)
        constraint_name = getattr(
            diagnostic,
            "constraint_name",
            None,
        )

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


# ---------------------------------------------------------------------
# Update workspace member role
# ---------------------------------------------------------------------


def update_workspace_member_role(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    target_user_id: UUID,
    new_role: str,
) -> WorkspaceMember:
    """
    Update a workspace member's role.

    Only the workspace owner can change member roles.
    The owner role cannot be assigned or modified through this operation.
    """

    # Validate before starting the database transaction.
    new_role = new_role.strip().lower()

    if new_role not in {"admin", "member"}:
        raise ValueError("Invalid workspace member role.")

    try:
        # Lock workspace first to serialize membership mutations.
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        actor_membership = _get_actor_membership(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
        )

        if actor_membership is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        if actor_membership.role != "owner":
            raise WorkspaceMemberPermissionError(
                "Only the workspace owner can change member roles."
            )

        if actor_id == target_user_id:
            raise WorkspaceMemberPermissionError(
                "You cannot change your own workspace role."
            )

        target_membership = db.scalar(
            select(WorkspaceMember)
            .options(joinedload(WorkspaceMember.user))
            .where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == target_user_id,
            )
            .with_for_update(of=WorkspaceMember)
        )

        if target_membership is None:
            raise WorkspaceMemberNotFoundError("Workspace member not found.")

        if target_membership.role == "owner":
            raise WorkspaceOwnerModificationError(
                "The workspace owner role cannot be changed here."
            )

        previous_role = target_membership.role
        target_membership.role = new_role

        db.commit()
        db.refresh(target_membership)

        logger.info(
            "Workspace member role updated: "
            "workspace_id=%s actor_id=%s target_user_id=%s "
            "previous_role=%s new_role=%s",
            workspace_id,
            actor_id,
            target_user_id,
            previous_role,
            new_role,
        )

        return target_membership

    except (
        WorkspaceMemberNotFoundError,
        WorkspaceMemberPermissionError,
        WorkspaceOwnerModificationError,
    ):
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Workspace member role update failed: workspace_id=%s",
            workspace_id,
        )
        raise


# ---------------------------------------------------------------------
# Remove workspace member
# ---------------------------------------------------------------------


def remove_workspace_member(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    target_user_id: UUID,
) -> None:
    """
    Remove a workspace member with authorization checks.

    Permissions:
    - Owner: can remove any non-owner member.
    - Admin: can remove regular members only.
    - Member: cannot remove other members.
    - Any user: cannot remove the workspace owner.
    - Any user: cannot remove themselves through this operation.
    """

    try:
        # Lock workspace before changing memberships.
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        actor_membership = _get_actor_membership(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
        )

        if actor_membership is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        target_membership = db.scalar(
            select(WorkspaceMember)
            .where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == target_user_id,
            )
            .with_for_update()
        )

        if target_membership is None:
            raise WorkspaceMemberNotFoundError("Workspace member not found.")

        if target_membership.role == "owner":
            raise WorkspaceOwnerModificationError(
                "The workspace owner cannot be removed."
            )

        if actor_id == target_user_id:
            raise WorkspaceMemberPermissionError(
                "You cannot remove yourself from this workspace."
            )

        # Owner can remove any non-owner member.
        # Admin can remove regular members only.
        if actor_membership.role == "owner":
            pass

        elif actor_membership.role == "admin" and target_membership.role == "member":
            pass

        else:
            raise WorkspaceMemberPermissionError(
                "You do not have permission to remove this member."
            )

        db.delete(target_membership)
        db.commit()

        logger.info(
            "Workspace member removed: workspace_id=%s actor_id=%s target_user_id=%s",
            workspace_id,
            actor_id,
            target_user_id,
        )

    except (
        WorkspaceMemberNotFoundError,
        WorkspaceMemberPermissionError,
        WorkspaceOwnerModificationError,
    ):
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Workspace member removal failed: workspace_id=%s",
            workspace_id,
        )
        raise
