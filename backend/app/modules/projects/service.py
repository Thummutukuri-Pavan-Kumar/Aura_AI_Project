import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.activity.service import record_activity_event
from app.modules.projects.models import Project
from app.modules.workspaces.models import Workspace, WorkspaceMember

logger = logging.getLogger(__name__)


class ProjectWorkspaceNotFoundError(Exception):
    """Raised when a workspace does not exist or is inaccessible."""


class ProjectNotFoundError(Exception):
    """Raised when a project does not exist in the requested workspace."""


class ProjectPermissionError(Exception):
    """Raised when the actor lacks permission to manage projects."""


class ProjectAlreadyExistsError(Exception):
    """Raised when a workspace already has a project with that name."""


class ProjectArchivedError(Exception):
    """Raised when attempting to update an archived project."""


def _lock_workspace(db: Session, workspace_id: UUID) -> Workspace:
    """Lock a workspace while performing a project mutation."""

    workspace = db.scalar(
        select(Workspace).where(Workspace.id == workspace_id).with_for_update()
    )

    if workspace is None:
        raise ProjectWorkspaceNotFoundError("Workspace not found.")

    return workspace


def _validate_workspace_ownership(
    db: Session,
    *,
    workspace_id: UUID,
) -> None:
    """Verify that exactly one owner membership matches Workspace.owner_id."""

    workspace = db.get(Workspace, workspace_id)

    if workspace is None:
        raise ProjectWorkspaceNotFoundError("Workspace not found.")

    owner_ids = list(
        db.scalars(
            select(WorkspaceMember.user_id).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == "owner",
            )
        ).all()
    )

    if len(owner_ids) != 1 or owner_ids[0] != workspace.owner_id:
        logger.error(
            "Workspace ownership integrity failure: workspace_id=%s",
            workspace_id,
        )

        raise ProjectPermissionError(
            "Workspace ownership configuration is inconsistent."
        )


def _get_membership(
    db: Session,
    workspace_id: UUID,
    user_id: UUID,
) -> WorkspaceMember:
    """Load the actor's membership in a workspace."""

    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )

    if membership is None:
        raise ProjectWorkspaceNotFoundError("Workspace not found.")

    return membership


def _require_manager(
    db: Session,
    workspace_id: UUID,
    user_id: UUID,
) -> WorkspaceMember:
    """Require a valid workspace owner or admin."""

    _validate_workspace_ownership(
        db,
        workspace_id=workspace_id,
    )

    membership = _get_membership(db, workspace_id, user_id)

    if membership.role not in {"owner", "admin"}:
        raise ProjectPermissionError(
            "Only workspace owners and admins can manage projects."
        )

    return membership


def _get_project(
    db: Session,
    workspace_id: UUID,
    project_id: UUID,
    *,
    lock: bool = False,
) -> Project:
    """Retrieve a project strictly within its workspace."""

    statement = select(Project).where(
        Project.id == project_id,
        Project.workspace_id == workspace_id,
    )

    if lock:
        statement = statement.with_for_update()

    project = db.scalar(statement)

    if project is None:
        raise ProjectNotFoundError("Project not found.")

    return project


def _is_duplicate_name_error(exc: IntegrityError) -> bool:
    """Identify the project workspace/name unique constraint violation."""

    original = getattr(exc, "orig", None)
    diagnostic = getattr(original, "diag", None)
    constraint_name = getattr(diagnostic, "constraint_name", None)

    return constraint_name == "uq_project_workspace_name"


def create_project(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    name: str,
    description: str | None,
) -> Project:
    """Create a project and record its activity atomically."""

    try:
        _lock_workspace(db, workspace_id)

        _require_manager(
            db,
            workspace_id,
            actor_id,
        )

        project = Project(
            workspace_id=workspace_id,
            name=name,
            description=description,
            created_by=actor_id,
        )

        db.add(project)
        db.flush()

        record_activity_event(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
            event_type="project.created",
            resource_type="project",
            resource_id=project.id,
        )

        db.commit()
        db.refresh(project)

        logger.info(
            "Project created: workspace_id=%s project_id=%s actor_id=%s",
            workspace_id,
            project.id,
            actor_id,
        )

        return project

    except IntegrityError as exc:
        db.rollback()

        if _is_duplicate_name_error(exc):
            raise ProjectAlreadyExistsError(
                "A project with this name already exists in the workspace."
            ) from exc

        logger.exception("Database integrity error while creating project.")
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Project creation failed: workspace_id=%s actor_id=%s",
            workspace_id,
            actor_id,
        )
        raise


def list_projects(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    limit: int,
    offset: int,
    include_archived: bool = False,
) -> tuple[list[Project], int]:
    """List projects accessible to a workspace member."""

    _get_membership(db, workspace_id, actor_id)

    filters = [Project.workspace_id == workspace_id]

    if not include_archived:
        filters.append(Project.is_archived.is_(False))

    total = db.scalar(select(func.count(Project.id)).where(*filters)) or 0

    projects = list(
        db.scalars(
            select(Project)
            .where(*filters)
            .order_by(Project.created_at.desc(), Project.id)
            .limit(limit)
            .offset(offset)
        ).all()
    )

    return projects, total


def get_project(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    actor_id: UUID,
) -> Project:
    """Retrieve a project after verifying workspace membership."""

    _get_membership(db, workspace_id, actor_id)

    return _get_project(
        db,
        workspace_id,
        project_id,
    )


def update_project(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    actor_id: UUID,
    changes: dict[str, str | None],
) -> Project:
    """Update project details and record actual changes atomically."""

    try:
        _lock_workspace(db, workspace_id)

        _require_manager(
            db,
            workspace_id,
            actor_id,
        )

        project = _get_project(
            db,
            workspace_id,
            project_id,
            lock=True,
        )

        if project.is_archived:
            raise ProjectArchivedError("Archived projects cannot be updated.")

        changed_fields = sorted(
            field
            for field, value in changes.items()
            if getattr(project, field) != value
        )

        for field in changed_fields:
            setattr(project, field, changes[field])

        if changed_fields:
            db.flush()

            record_activity_event(
                db,
                workspace_id=workspace_id,
                actor_id=actor_id,
                event_type="project.updated",
                resource_type="project",
                resource_id=project.id,
                metadata={"changed_fields": changed_fields},
            )

        db.commit()
        db.refresh(project)

        if changed_fields:
            logger.info(
                "Project updated: workspace_id=%s project_id=%s actor_id=%s",
                workspace_id,
                project_id,
                actor_id,
            )

        return project

    except IntegrityError as exc:
        db.rollback()

        if _is_duplicate_name_error(exc):
            raise ProjectAlreadyExistsError(
                "A project with this name already exists in the workspace."
            ) from exc

        logger.exception("Database integrity error while updating project.")
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Project update failed: workspace_id=%s project_id=%s",
            workspace_id,
            project_id,
        )
        raise


def archive_project(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    actor_id: UUID,
) -> Project:
    """Archive a project and record its first archival transition."""

    try:
        _lock_workspace(db, workspace_id)

        _require_manager(
            db,
            workspace_id,
            actor_id,
        )

        project = _get_project(
            db,
            workspace_id,
            project_id,
            lock=True,
        )

        if not project.is_archived:
            project.is_archived = True

            record_activity_event(
                db,
                workspace_id=workspace_id,
                actor_id=actor_id,
                event_type="project.archived",
                resource_type="project",
                resource_id=project.id,
            )

        db.commit()
        db.refresh(project)

        logger.info(
            "Project archived: workspace_id=%s project_id=%s actor_id=%s",
            workspace_id,
            project_id,
            actor_id,
        )

        return project

    except Exception:
        db.rollback()

        logger.exception(
            "Project archival failed: workspace_id=%s project_id=%s",
            workspace_id,
            project_id,
        )
        raise
