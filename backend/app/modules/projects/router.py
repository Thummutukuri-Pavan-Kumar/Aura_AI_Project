from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.projects.schemas import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.modules.projects.service import (
    ProjectAlreadyExistsError,
    ProjectArchivedError,
    ProjectNotFoundError,
    ProjectPermissionError,
    ProjectWorkspaceNotFoundError,
    archive_project,
    create_project,
    get_project,
    list_projects,
    update_project,
)
from app.modules.workspaces.dependencies import (
    get_workspace_membership,
    require_workspace_roles,
)
from app.modules.workspaces.models import WorkspaceMember

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects",
    tags=["Projects"],
)


def _raise_project_http_exception(exc: Exception) -> None:
    """Translate project service exceptions into HTTP errors."""

    if isinstance(
        exc,
        (ProjectWorkspaceNotFoundError, ProjectNotFoundError),
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ProjectPermissionError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ProjectAlreadyExistsError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ProjectArchivedError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    raise exc


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_endpoint(
    workspace_id: UUID,
    payload: ProjectCreateRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    """Create a project in a workspace."""

    try:
        return create_project(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            name=payload.name,
            description=payload.description,
        )
    except (
        ProjectWorkspaceNotFoundError,
        ProjectPermissionError,
        ProjectAlreadyExistsError,
    ) as exc:
        _raise_project_http_exception(exc)


@router.get(
    "",
    response_model=ProjectListResponse,
)
def list_projects_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
) -> ProjectListResponse:
    """List projects accessible to a workspace member."""

    try:
        projects, total = list_projects(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )

        return ProjectListResponse(
            items=projects,
            total=total,
        )
    except ProjectWorkspaceNotFoundError as exc:
        _raise_project_http_exception(exc)


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)
def get_project_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    """Retrieve a project within a workspace."""

    try:
        return get_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=membership.user_id,
        )
    except (
        ProjectWorkspaceNotFoundError,
        ProjectNotFoundError,
    ) as exc:
        _raise_project_http_exception(exc)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)
def update_project_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    payload: ProjectUpdateRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    """Update a project as a workspace owner or admin."""

    try:
        return update_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=membership.user_id,
            changes=payload.model_dump(exclude_unset=True),
        )
    except (
        ProjectWorkspaceNotFoundError,
        ProjectNotFoundError,
        ProjectPermissionError,
        ProjectAlreadyExistsError,
        ProjectArchivedError,
    ) as exc:
        _raise_project_http_exception(exc)


@router.post(
    "/{project_id}/archive",
    response_model=ProjectResponse,
)
def archive_project_endpoint(
    workspace_id: UUID,
    project_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    """Archive a project as a workspace owner or admin."""

    try:
        return archive_project(
            db,
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=membership.user_id,
        )
    except (
        ProjectWorkspaceNotFoundError,
        ProjectNotFoundError,
        ProjectPermissionError,
    ) as exc:
        _raise_project_http_exception(exc)
