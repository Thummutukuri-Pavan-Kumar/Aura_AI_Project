import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.projects.models import Project
from app.modules.tasks.models import Task
from app.modules.workspaces.models import Workspace, WorkspaceMember

logger = logging.getLogger(__name__)


class TaskWorkspaceNotFoundError(Exception):
    """Raised when a workspace does not exist or is inaccessible."""


class TaskProjectNotFoundError(Exception):
    """Raised when a project does not exist in the requested workspace."""


class TaskNotFoundError(Exception):
    """Raised when a task does not exist in the requested project."""


class TaskPermissionError(Exception):
    """Raised when the actor lacks permission to perform an operation."""


class TaskAssignmentError(Exception):
    """Raised when a task is assigned to an invalid workspace user."""


class TaskArchivedProjectError(Exception):
    """Raised when modifying a task in an archived project."""


def _get_membership(
    db: Session,
    *,
    workspace_id: UUID,
    user_id: UUID,
) -> WorkspaceMember:
    """Retrieve the actor's membership in a workspace."""

    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )

    if membership is None:
        raise TaskWorkspaceNotFoundError("Workspace not found.")

    return membership


def _validate_workspace_ownership(
    db: Session,
    *,
    workspace_id: UUID,
) -> None:
    """Validate consistency between workspace ownership and owner membership."""

    workspace = db.get(Workspace, workspace_id)

    if workspace is None:
        raise TaskWorkspaceNotFoundError("Workspace not found.")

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

        raise TaskPermissionError("Workspace ownership configuration is inconsistent.")


def _get_project(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    lock: bool = False,
) -> Project:
    """Retrieve a project within its workspace."""

    statement = select(Project).where(
        Project.id == project_id,
        Project.workspace_id == workspace_id,
    )

    if lock:
        statement = statement.with_for_update()

    project = db.scalar(statement)

    if project is None:
        raise TaskProjectNotFoundError("Project not found.")

    return project


def _get_task(
    db: Session,
    *,
    project_id: UUID,
    task_id: UUID,
    lock: bool = False,
) -> Task:
    """Retrieve a task strictly within its project."""

    statement = select(Task).where(
        Task.id == task_id,
        Task.project_id == project_id,
    )

    if lock:
        statement = statement.with_for_update()

    task = db.scalar(statement)

    if task is None:
        raise TaskNotFoundError("Task not found.")

    return task


def _validate_assignee(
    db: Session,
    *,
    workspace_id: UUID,
    assigned_to: UUID | None,
) -> None:
    """Ensure an assigned user belongs to the same workspace."""

    if assigned_to is None:
        return

    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == assigned_to,
        )
    )

    if membership is None:
        raise TaskAssignmentError("The assigned user must belong to this workspace.")


def _ensure_project_active(project: Project) -> None:
    """Prevent task mutations in archived projects."""

    if project.is_archived:
        raise TaskArchivedProjectError("Tasks in archived projects cannot be modified.")


def create_task(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    actor_id: UUID,
    title: str,
    description: str | None,
    status: str,
    priority: str,
    assigned_to: UUID | None,
    due_date: datetime | None,
) -> Task:
    """Create a task for a workspace member."""

    try:
        _get_membership(
            db,
            workspace_id=workspace_id,
            user_id=actor_id,
        )

        project = _get_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            lock=True,
        )

        _ensure_project_active(project)

        _validate_assignee(
            db,
            workspace_id=workspace_id,
            assigned_to=assigned_to,
        )

        task = Task(
            project_id=project_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            assigned_to=assigned_to,
            created_by=actor_id,
            due_date=due_date,
        )

        db.add(task)
        db.flush()
        db.commit()
        db.refresh(task)

        logger.info(
            "Task created: workspace_id=%s project_id=%s task_id=%s actor_id=%s",
            workspace_id,
            project_id,
            task.id,
            actor_id,
        )

        return task

    except Exception:
        db.rollback()

        logger.exception(
            "Task creation failed: workspace_id=%s project_id=%s actor_id=%s",
            workspace_id,
            project_id,
            actor_id,
        )
        raise


def list_tasks(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    actor_id: UUID,
    limit: int,
    offset: int,
    status: str | None = None,
    priority: str | None = None,
    assigned_to: UUID | None = None,
    unassigned_only: bool = False,
) -> tuple[list[Task], int]:
    """List tasks after validating workspace membership."""

    _get_membership(
        db,
        workspace_id=workspace_id,
        user_id=actor_id,
    )

    _get_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
    )

    filters = [Task.project_id == project_id]

    if status is not None:
        filters.append(Task.status == status)

    if priority is not None:
        filters.append(Task.priority == priority)

    if assigned_to is not None and unassigned_only:
        raise ValueError("assigned_to and unassigned_only cannot be used together.")

    if assigned_to is not None:
        filters.append(Task.assigned_to == assigned_to)

    if unassigned_only:
        filters.append(Task.assigned_to.is_(None))

    total = db.scalar(select(func.count(Task.id)).where(*filters)) or 0

    tasks = list(
        db.scalars(
            select(Task)
            .where(*filters)
            .order_by(Task.created_at.desc(), Task.id)
            .limit(limit)
            .offset(offset)
        ).all()
    )

    return tasks, total


def get_task(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    actor_id: UUID,
) -> Task:
    """Retrieve a task after validating workspace membership."""

    _get_membership(
        db,
        workspace_id=workspace_id,
        user_id=actor_id,
    )

    _get_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
    )

    return _get_task(
        db,
        project_id=project_id,
        task_id=task_id,
    )


def update_task(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    actor_id: UUID,
    changes: dict[str, object],
) -> Task:
    """Update task details as a workspace member."""

    try:
        _get_membership(
            db,
            workspace_id=workspace_id,
            user_id=actor_id,
        )

        project = _get_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            lock=True,
        )

        _ensure_project_active(project)

        task = _get_task(
            db,
            project_id=project_id,
            task_id=task_id,
            lock=True,
        )

        if "assigned_to" in changes:
            _validate_assignee(
                db,
                workspace_id=workspace_id,
                assigned_to=changes["assigned_to"],
            )

        for field, value in changes.items():
            setattr(task, field, value)

        db.flush()
        db.commit()
        db.refresh(task)

        logger.info(
            "Task updated: workspace_id=%s project_id=%s task_id=%s actor_id=%s",
            workspace_id,
            project_id,
            task_id,
            actor_id,
        )

        return task

    except Exception:
        db.rollback()

        logger.exception(
            "Task update failed: workspace_id=%s project_id=%s task_id=%s",
            workspace_id,
            project_id,
            task_id,
        )
        raise


def delete_task(
    db: Session,
    *,
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    actor_id: UUID,
) -> None:
    """Delete an actor's own task or any task as a workspace manager."""

    try:
        membership = _get_membership(
            db,
            workspace_id=workspace_id,
            user_id=actor_id,
        )

        project = _get_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            lock=True,
        )

        _ensure_project_active(project)

        task = _get_task(
            db,
            project_id=project_id,
            task_id=task_id,
            lock=True,
        )

        if membership.role in {"owner", "admin"}:
            _validate_workspace_ownership(
                db,
                workspace_id=workspace_id,
            )
        elif task.created_by != actor_id:
            raise TaskPermissionError("You can only delete tasks that you created.")

        db.delete(task)
        db.commit()

        logger.info(
            "Task deleted: workspace_id=%s project_id=%s task_id=%s actor_id=%s",
            workspace_id,
            project_id,
            task_id,
            actor_id,
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Task deletion failed: workspace_id=%s project_id=%s task_id=%s",
            workspace_id,
            project_id,
            task_id,
        )
        raise
