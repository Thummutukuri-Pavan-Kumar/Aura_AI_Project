
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.tasks.schemas import (
    TaskListResponse,
    TaskPriority,
    TaskStatus,
)
from app.modules.tasks.service import (
    TaskAssignmentError,
    TaskProjectNotFoundError,
    TaskWorkspaceNotFoundError,
    list_workspace_tasks,
)
from app.modules.workspaces.dependencies import get_workspace_membership
from app.modules.workspaces.models import WorkspaceMember

workspace_tasks_router = APIRouter(
    prefix="/workspaces/{workspace_id}/tasks",
    tags=["Tasks"],
)


@workspace_tasks_router.get(
    "",
    response_model=TaskListResponse,
)
def list_workspace_tasks_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    project_id: UUID | None = None,
    task_status: Annotated[
        TaskStatus | None,
        Query(alias="status"),
    ] = None,
    priority: TaskPriority | None = None,
    assigned_to: UUID | None = None,
    unassigned_only: bool = False,
    search: Annotated[
        str | None,
        Query(max_length=200),
    ] = None,
    due_after: AwareDatetime | None = None,
    due_before: AwareDatetime | None = None,
    overdue_only: bool = False,
    include_archived_projects: bool = False,
) -> TaskListResponse:
    """List workspace tasks with filtering and pagination."""

    try:
        tasks, total = list_workspace_tasks(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            limit=limit,
            offset=offset,
            project_id=project_id,
            status=task_status,
            priority=priority,
            assigned_to=assigned_to,
            unassigned_only=unassigned_only,
            search=search,
            due_after=due_after,
            due_before=due_before,
            overdue_only=overdue_only,
            include_archived_projects=include_archived_projects,
        )

        return TaskListResponse(
            items=tasks,
            total=total,
        )

    except (
        TaskWorkspaceNotFoundError,
        TaskProjectNotFoundError,
        TaskAssignmentError,
        ValueError,
    ) as exc:
        if isinstance(
            exc,
            (
                TaskWorkspaceNotFoundError,
                TaskProjectNotFoundError,
            ),
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
