from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.tasks.schemas import (
    TaskCreateRequest,
    TaskListResponse,
    TaskPriority,
    TaskResponse,
    TaskStatus,
    TaskUpdateRequest,
)
from app.modules.tasks.service import (
    TaskArchivedProjectError,
    TaskAssignmentError,
    TaskNotFoundError,
    TaskPermissionError,
    TaskProjectNotFoundError,
    TaskWorkspaceNotFoundError,
    create_task,
    delete_task,
    get_task,
    list_tasks,
    update_task,
)
from app.modules.workspaces.dependencies import get_workspace_membership
from app.modules.workspaces.models import WorkspaceMember

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}/tasks",
    tags=["Tasks"],
)


def _raise_task_http_exception(exc: Exception) -> None:
    """Translate task service exceptions into HTTP errors."""

    if isinstance(
        exc,
        (
            TaskWorkspaceNotFoundError,
            TaskProjectNotFoundError,
            TaskNotFoundError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if isinstance(exc, TaskPermissionError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    if isinstance(exc, TaskAssignmentError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if isinstance(exc, TaskArchivedProjectError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ValueError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    raise exc


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    payload: TaskCreateRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    """Create a task in a project accessible to the workspace member."""

    try:
        return create_task(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=membership.user_id,
            title=payload.title,
            description=payload.description,
            status=payload.status,
            priority=payload.priority,
            assigned_to=payload.assigned_to,
            due_date=payload.due_date,
        )
    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        TaskPermissionError,
        TaskAssignmentError,
        TaskArchivedProjectError,
    ) as exc:
        _raise_task_http_exception(exc)


@router.get(
    "",
    response_model=TaskListResponse,
)
def list_tasks_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    task_status: Annotated[
        TaskStatus | None,
        Query(alias="status"),
    ] = None,
    priority: TaskPriority | None = None,
    assigned_to: UUID | None = None,
    unassigned_only: bool = False,
) -> TaskListResponse:
    """List project tasks with optional filters and pagination."""

    try:
        tasks, total = list_tasks(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=membership.user_id,
            limit=limit,
            offset=offset,
            status=task_status,
            priority=priority,
            assigned_to=assigned_to,
            unassigned_only=unassigned_only,
        )

        return TaskListResponse(
            items=tasks,
            total=total,
        )

    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        ValueError,
    ) as exc:
        _raise_task_http_exception(exc)


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
)
def get_task_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    """Retrieve a task within its project and workspace."""

    try:
        return get_task(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            task_id=task_id,
            actor_id=membership.user_id,
        )
    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        TaskNotFoundError,
    ) as exc:
        _raise_task_http_exception(exc)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
)
def update_task_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    payload: TaskUpdateRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    """Update a task as a workspace member."""

    try:
        return update_task(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            task_id=task_id,
            actor_id=membership.user_id,
            changes=payload.model_dump(exclude_unset=True),
        )
    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        TaskNotFoundError,
        TaskPermissionError,
        TaskAssignmentError,
        TaskArchivedProjectError,
    ) as exc:
        _raise_task_http_exception(exc)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_task_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    task_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete an actor's own task or any task as a workspace manager."""

    try:
        delete_task(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            task_id=task_id,
            actor_id=membership.user_id,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        TaskNotFoundError,
        TaskPermissionError,
        TaskArchivedProjectError,
    ) as exc:
        _raise_task_http_exception(exc)
