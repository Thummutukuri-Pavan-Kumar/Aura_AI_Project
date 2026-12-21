
import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modules.activity.service import record_activity_event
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
    workspace = Workspace(name=name, owner_id=owner.id)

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
        .order_by(Workspace.created_at.desc(), Workspace.id.asc())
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
    workspace_id: UUID,
    actor_id: UUID,
    name: str,
) -> Workspace:
    """Update workspace information after transactional authorization."""
    try:
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        _require_actor_roles(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            allowed_roles={"owner", "admin"},
        )

        changed_fields: list[str] = []

        if workspace.name != name:
            workspace.name = name
            changed_fields.append("name")

        if changed_fields:
            record_activity_event(
                db,
                workspace_id=workspace_id,
                actor_id=actor_id,
                event_type="workspace.updated",
                resource_type="workspace",
                resource_id=workspace_id,
                metadata={
                    "changed_fields": changed_fields,
                },
            )

        db.commit()
        db.refresh(workspace)

        logger.info(
            "Workspace updated: workspace_id=%s actor_id=%s",
            workspace_id,
            actor_id,
        )
        return workspace

    except Exception:
        db.rollback()
        logger.exception(
            "Workspace update failed: workspace_id=%s",
            workspace_id,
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

    Membership mutation services must acquire this lock first so concurrent
    mutations for the same workspace follow a consistent locking order.
    """
    statement = (
        select(Workspace)
        .where(Workspace.id == workspace_id)
        .with_for_update()
    )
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


def _validate_workspace_ownership(
    db: Session,
    *,
    workspace_id: UUID,
) -> None:
    """
    Verify that exactly one owner membership matches Workspace.owner_id.

    The workspace row must already be locked by the calling service.
    """
    workspace = db.get(Workspace, workspace_id)

    if workspace is None:
        raise WorkspaceMemberNotFoundError("Workspace not found.")

    owner_ids = list(
        db.scalars(
            select(WorkspaceMember.user_id).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == "owner",
            )
        ).all()
    )

    if owner_ids != [workspace.owner_id]:
        logger.error(
            "Workspace ownership integrity failure: workspace_id=%s",
            workspace_id,
        )
        raise WorkspaceMemberPermissionError(
            "Workspace ownership configuration is inconsistent."
        )


def _require_actor_roles(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    allowed_roles: set[str],
) -> WorkspaceMember:
    """
    Require consistent workspace ownership and an authorized actor.

    The caller must lock the workspace before invoking this helper.
    """
    _validate_workspace_ownership(
        db,
        workspace_id=workspace_id,
    )

    actor_membership = _get_actor_membership(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
    )

    if actor_membership is None:
        raise WorkspaceMemberNotFoundError("Workspace not found.")

    if actor_membership.role not in allowed_roles:
        raise WorkspaceMemberPermissionError(
            "You do not have permission to perform this action."
        )

    return actor_membership


# ---------------------------------------------------------------------
# Add workspace member
# ---------------------------------------------------------------------


def add_workspace_member(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    email: str,
) -> WorkspaceMember:
    """Add an existing active user after checking actor access."""
    normalized_email = email.strip().lower()

    try:
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        _require_actor_roles(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            allowed_roles={"owner", "admin"},
        )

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

        record_activity_event(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            event_type="member.added",
            resource_type="member",
            resource_id=user.id,
        )

        db.commit()
        db.refresh(membership)

        logger.info(
            "Workspace member added: workspace_id=%s actor_id=%s user_id=%s",
            workspace_id,
            actor_id,
            user.id,
        )
        return membership

    except (
        WorkspaceMemberNotFoundError,
        WorkspaceUserNotFoundError,
        WorkspaceMemberAlreadyExistsError,
        WorkspaceMemberPermissionError,
    ):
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

    Only the workspace owner can change roles. The owner role cannot be
    assigned or modified through this operation.
    """
    new_role = new_role.strip().lower()

    if new_role not in {"admin", "member"}:
        raise ValueError("Invalid workspace member role.")

    try:
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        _require_actor_roles(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            allowed_roles={"owner"},
        )

        if actor_id == target_user_id:
            raise WorkspaceOwnerModificationError(
                "The workspace owner cannot change their own role."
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
                "The workspace owner cannot be modified."
            )

        old_role = target_membership.role

        if old_role != new_role:
            target_membership.role = new_role

            record_activity_event(
                db,
                workspace_id=workspace_id,
                actor_id=actor_id,
                event_type="member.role_changed",
                resource_type="member",
                resource_id=target_user_id,
                metadata={
                    "old_role": old_role,
                    "new_role": new_role,
                },
            )

        db.commit()
        db.refresh(target_membership)

        logger.info(
            "Workspace member role updated: "
            "workspace_id=%s actor_id=%s target_user_id=%s new_role=%s",
            workspace_id,
            actor_id,
            target_user_id,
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

    Owner: may remove any non-owner member.
    Admin: may remove regular members only.
    Member: may not remove members.
    No actor may remove the owner or themselves through this operation.
    """
    try:
        workspace = _lock_workspace(
            db,
            workspace_id=workspace_id,
        )

        if workspace is None:
            raise WorkspaceMemberNotFoundError("Workspace not found.")

        actor_membership = _require_actor_roles(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            allowed_roles={"owner", "admin"},
        )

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

        if actor_membership.role == "owner":
            pass
        elif (
            actor_membership.role == "admin"
            and target_membership.role == "member"
        ):
            pass
        else:
            raise WorkspaceMemberPermissionError(
                "You do not have permission to remove this member."
            )

        record_activity_event(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            event_type="member.removed",
            resource_type="member",
            resource_id=target_user_id,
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
