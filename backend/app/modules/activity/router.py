from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.activity.schemas import ActivityEventListResponse
from app.modules.activity.service import (
    list_workspace_activity_events,
)
from app.modules.workspaces.dependencies import (
    get_workspace_membership,
)
from app.modules.workspaces.models import WorkspaceMember

router = APIRouter(
    prefix="/workspaces",
    tags=["Activity"],
)


@router.get(
    "/{workspace_id}/activity",
    response_model=ActivityEventListResponse,
)
def list_workspace_activity_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ActivityEventListResponse:
    """List activity events visible to workspace members."""

    events, total = list_workspace_activity_events(
        db,
        workspace_id=workspace_id,
        limit=limit,
        offset=offset,
    )

    return ActivityEventListResponse(
        items=events,
        total=total,
    )