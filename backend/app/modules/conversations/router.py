from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.conversations import service
from app.modules.conversations.schemas import (
    ConversationCreateRequest,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdateRequest,
    MessageListResponse,
)
from app.modules.users.models import User
from app.modules.workspaces.dependencies import get_workspace_membership
from app.modules.workspaces.models import WorkspaceMember

router = APIRouter(
    prefix="/workspaces/{workspace_id}/conversations",
    tags=["Conversations"],
)


def _raise_conversation_http_exception(exc: Exception) -> None:
    """Translate conversation service exceptions into HTTP errors."""

    if isinstance(
        exc,
        (
            service.ConversationWorkspaceNotFoundError,
            service.ConversationNotFoundError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if isinstance(exc, service.ConversationPermissionError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    raise exc


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    workspace_id: UUID,
    payload: ConversationCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    """Create a conversation inside a workspace."""

    try:
        return service.create_conversation(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            title=payload.title,
            visibility=payload.visibility,
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)


@router.get(
    "",
    response_model=ConversationListResponse,
)
def list_conversations(
    workspace_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    include_archived: bool = False,
) -> ConversationListResponse:
    """List conversations visible to the current workspace member."""

    try:
        items, total = service.list_conversations(
            db,
            workspace_id=workspace_id,
            actor_id=current_user.id,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )

        return ConversationListResponse(
            items=items,
            total=total,
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
)
def get_conversation(
    workspace_id: UUID,
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    """Retrieve a conversation by its ID."""

    try:
        return service.get_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=current_user.id,
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)


@router.get(
    "/{conversation_id}/messages",
    response_model=MessageListResponse,
)
def list_messages(
    workspace_id: UUID,
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MessageListResponse:
    """Retrieve paginated message history."""

    try:
        items, total = service.list_messages(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=current_user.id,
            limit=limit,
            offset=offset,
        )

        return MessageListResponse(
            items=items,
            total=total,
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
)
def update_conversation(
    workspace_id: UUID,
    conversation_id: UUID,
    payload: ConversationUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    """Update conversation title or visibility."""

    try:
        return service.update_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=current_user.id,
            changes=payload.model_dump(exclude_unset=True),
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)


@router.post(
    "/{conversation_id}/archive",
    response_model=ConversationResponse,
)
def archive_conversation(
    workspace_id: UUID,
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    """Archive a conversation."""

    try:
        return service.archive_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=current_user.id,
        )

    except Exception as exc:
        _raise_conversation_http_exception(exc)