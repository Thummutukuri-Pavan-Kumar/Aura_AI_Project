from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.workspaces.dependencies import (
    get_workspace_membership,
    require_workspace_roles,
)
from app.modules.workspaces.models import WorkspaceMember
from app.modules.workspaces.schemas import (
    AddWorkspaceMemberRequest,
    UpdateWorkspaceMemberRoleRequest,
    WorkspaceCreateRequest,
    WorkspaceListResponse,
    WorkspaceMemberListResponse,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.modules.workspaces.service import (
    WorkspaceMemberAlreadyExistsError,
    WorkspaceMemberNotFoundError,
    WorkspaceMemberPermissionError,
    WorkspaceOwnerModificationError,
    WorkspaceUserNotFoundError,
    add_workspace_member,
    create_workspace,
    get_workspace,
    list_user_workspaces,
    list_workspace_members,
    remove_workspace_member,
    update_workspace,
    update_workspace_member_role,
)

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_workspace_endpoint(
    payload: WorkspaceCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceResponse:
    """Create a workspace for the authenticated user."""
    return create_workspace(
        db,
        name=payload.name,
        owner=current_user,
    )


@router.get("", response_model=WorkspaceListResponse)
def list_workspaces_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> WorkspaceListResponse:
    """List workspaces accessible to the authenticated user."""
    workspaces, total = list_user_workspaces(
        db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )
    return WorkspaceListResponse(items=workspaces, total=total)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
)
def get_workspace_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceResponse:
    """Retrieve a workspace after verifying membership."""
    workspace = get_workspace(db, workspace_id=workspace_id)
    if workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found.",
        )
    return workspace


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
)
def update_workspace_endpoint(
    workspace_id: UUID,
    payload: WorkspaceUpdateRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceResponse:
    """Update workspace information as its owner or an admin."""
    try:
        return update_workspace(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            name=payload.name,
        )
    except WorkspaceMemberNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except WorkspaceMemberPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_workspace_member_endpoint(
    workspace_id: UUID,
    payload: AddWorkspaceMemberRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceMemberResponse:
    """Add an existing active user as a workspace member."""
    try:
        member = add_workspace_member(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            email=str(payload.email),
        )
    except WorkspaceMemberNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except WorkspaceUserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except WorkspaceMemberAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except WorkspaceMemberPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return WorkspaceMemberResponse(
        id=member.id,
        user_id=member.user_id,
        role=member.role,
        joined_at=member.joined_at,
        email=member.user.email,
    )


@router.get(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberListResponse,
)
def list_workspace_members_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> WorkspaceMemberListResponse:
    """List workspace members after verifying membership."""
    members, total = list_workspace_members(
        db,
        workspace_id=workspace_id,
        limit=limit,
        offset=offset,
    )

    items = [
        WorkspaceMemberResponse(
            id=member.id,
            user_id=member.user_id,
            role=member.role,
            joined_at=member.joined_at,
            email=member.user.email,
        )
        for member in members
    ]

    return WorkspaceMemberListResponse(items=items, total=total)


@router.patch(
    "/{workspace_id}/members/{user_id}/role",
    response_model=WorkspaceMemberResponse,
)
def update_workspace_member_role_endpoint(
    workspace_id: UUID,
    user_id: UUID,
    payload: UpdateWorkspaceMemberRoleRequest,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceMemberResponse:
    """Update a member's role as the workspace owner."""
    try:
        member = update_workspace_member_role(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            target_user_id=user_id,
            new_role=payload.role,
        )
    except WorkspaceMemberNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except WorkspaceMemberPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except WorkspaceOwnerModificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return WorkspaceMemberResponse(
        id=member.id,
        user_id=member.user_id,
        role=member.role,
        joined_at=member.joined_at,
        email=member.user.email,
    )


@router.delete(
    "/{workspace_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_workspace_member_endpoint(
    workspace_id: UUID,
    user_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(require_workspace_roles("owner", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Remove a workspace member with role-based authorization."""
    try:
        remove_workspace_member(
            db,
            workspace_id=workspace_id,
            actor_id=membership.user_id,
            target_user_id=user_id,
        )
    except WorkspaceMemberNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except WorkspaceMemberPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except WorkspaceOwnerModificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
