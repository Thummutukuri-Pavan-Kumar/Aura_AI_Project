from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.modules.activity.models import ActivityEvent
from app.modules.auth.models import OAuthIdentity
from app.modules.conversations.models import Conversation, Message
from app.modules.documents.models import Document, DocumentChunk
from app.modules.outbox.models import OutboxEvent
from app.modules.projects.models import Project
from app.modules.tasks.models import Task
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


class AppMetadata(Base):
    """Store basic application metadata."""

    __tablename__ = "app_metadata"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    value: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


__all__ = [
    "AppMetadata",
    "User",
    "Workspace",
    "WorkspaceMember",
    "Project",
    "Task",
    "Conversation",
    "Message",
    "Document",
    "DocumentChunk",
    "OutboxEvent",
    "OAuthIdentity",
    "ActivityEvent",
]