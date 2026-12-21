from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ActivityEventResponse(BaseModel):
    """Expose a workspace activity event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    resource_type: str
    resource_id: UUID | None
    actor_id: UUID | None
    metadata: dict[str, Any] = Field(
        validation_alias="event_metadata",
    )
    created_at: datetime


class ActivityEventListResponse(BaseModel):
    """Return a paginated collection of activity events."""

    items: list[ActivityEventResponse]
    total: int