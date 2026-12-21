from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.activity.models import (
    ACTIVITY_EVENT_TYPES,
    ACTIVITY_RESOURCE_TYPES,
    ActivityEvent,
)


def record_activity_event(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID | None,
    event_type: str,
    resource_type: str,
    resource_id: UUID | None,
    metadata: dict[str, Any] | None = None,
) -> ActivityEvent:
    """Add a validated activity event to the current transaction.

    This function deliberately does not flush or commit. The calling
    business service owns the transaction and must commit or roll back
    the activity event together with its business operation.
    """

    if event_type not in ACTIVITY_EVENT_TYPES:
        raise ValueError(f"Unsupported activity event type: {event_type}")

    if resource_type not in ACTIVITY_RESOURCE_TYPES:
        raise ValueError(
            f"Unsupported activity resource type: {resource_type}"
        )

    event = ActivityEvent(
        workspace_id=workspace_id,
        actor_id=actor_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        event_metadata=dict(metadata or {}),
    )

    db.add(event)

    return event
def list_workspace_activity_events(
    db: Session,
    *,
    workspace_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ActivityEvent], int]:
    """Return paginated activity events for a workspace."""

    filters = ActivityEvent.workspace_id == workspace_id

    total = db.scalar(
        select(func.count(ActivityEvent.id)).where(filters)
    ) or 0

    statement = (
        select(ActivityEvent)
        .where(filters)
        .order_by(
            ActivityEvent.created_at.desc(),
            ActivityEvent.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )

    events = list(db.scalars(statement).all())

    return events, total