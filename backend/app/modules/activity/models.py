
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

ACTIVITY_EVENT_TYPES = (
    "project.created",
    "project.updated",
    "project.archived",
    "task.created",
    "task.updated",
    "task.deleted",
    "document.uploaded",
    "document.deleted",
    "workspace.updated",
    "member.added",
    "member.role_changed",
    "member.removed",
)

ACTIVITY_RESOURCE_TYPES = (
    "project",
    "task",
    "document",
    "workspace",
    "member",
)


class ActivityEvent(Base):
    """Represent an auditable event within a workspace."""

    __tablename__ = "activity_events"

    __table_args__ = (
        CheckConstraint(
            "event_type IN ("
            "'project.created', "
            "'project.updated', "
            "'project.archived', "
            "'task.created', "
            "'task.updated', "
            "'task.deleted', "
            "'document.uploaded', "
            "'document.deleted', "
            "'workspace.updated', "
            "'member.added', "
            "'member.role_changed', "
            "'member.removed'"
            ")",
            name="ck_activity_events_event_type",
        ),
        CheckConstraint(
            "resource_type IN ("
            "'project', 'task', 'document', 'workspace', 'member'"
            ")",
            name="ck_activity_events_resource_type",
        ),
        Index(
            "ix_activity_events_workspace_created",
            "workspace_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )

    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    resource_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
    )

    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
