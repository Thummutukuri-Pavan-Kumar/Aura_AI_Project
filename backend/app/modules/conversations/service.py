import logging
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.conversations.models import Conversation, Message
from app.modules.workspaces.models import WorkspaceMember

logger = logging.getLogger(__name__)


class ConversationWorkspaceNotFoundError(Exception):
    """Raised when a workspace is missing or inaccessible."""


class ConversationNotFoundError(Exception):
    """Raised when a conversation is missing or private to another user."""


class ConversationPermissionError(Exception):
    """Raised when the actor cannot manage a conversation."""


def _require_membership(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
) -> WorkspaceMember:
    """Ensure the actor is a member of the requested workspace."""

    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == actor_id,
        )
    )

    if membership is None:
        raise ConversationWorkspaceNotFoundError("Workspace not found.")

    return membership


def _get_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
    lock: bool = False,
) -> Conversation:
    """Retrieve a conversation while enforcing workspace and privacy scope."""

    statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.workspace_id == workspace_id,
    )

    if lock:
        statement = statement.with_for_update()

    conversation = db.scalar(statement)

    if conversation is None:
        raise ConversationNotFoundError("Conversation not found.")

    # Private conversations are visible only to their creator.
    # Workspace ownership and administrator roles do not override privacy.
    if (
        conversation.visibility == "private"
        and conversation.created_by != actor_id
    ):
        raise ConversationNotFoundError("Conversation not found.")

    return conversation


def create_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    title: str,
    visibility: str,
) -> Conversation:
    """Create a conversation for a current workspace member."""

    try:
        _require_membership(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
        )

        conversation = Conversation(
            workspace_id=workspace_id,
            created_by=actor_id,
            title=title,
            visibility=visibility,
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        logger.info(
            "Conversation created: workspace_id=%s conversation_id=%s actor_id=%s",
            workspace_id,
            conversation.id,
            actor_id,
        )

        return conversation

    except Exception:
        db.rollback()

        logger.exception(
            "Conversation creation failed: workspace_id=%s actor_id=%s",
            workspace_id,
            actor_id,
        )

        raise


def list_conversations(
    db: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    limit: int,
    offset: int,
    include_archived: bool = False,
) -> tuple[list[Conversation], int]:
    """List the actor's private conversations and workspace-visible ones."""

    _require_membership(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
    )

    filters = [
        Conversation.workspace_id == workspace_id,
        or_(
            Conversation.created_by == actor_id,
            Conversation.visibility == "workspace",
        ),
    ]

    if not include_archived:
        filters.append(Conversation.is_archived.is_(False))

    total = (
        db.scalar(
            select(func.count(Conversation.id)).where(*filters)
        )
        or 0
    )

    conversations = list(
        db.scalars(
            select(Conversation)
            .where(*filters)
            .order_by(
                Conversation.updated_at.desc(),
                Conversation.id,
            )
            .limit(limit)
            .offset(offset)
        ).all()
    )

    return conversations, total


def get_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
) -> Conversation:
    """Retrieve a conversation the actor is allowed to see."""

    _require_membership(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
    )

    return _get_conversation(
        db,
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        actor_id=actor_id,
    )


def list_messages(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
    limit: int,
    offset: int,
) -> tuple[list[Message], int]:
    """Return chronological message history for a visible conversation."""

    _require_membership(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
    )

    _get_conversation(
        db,
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        actor_id=actor_id,
    )

    filters = [
        Message.conversation_id == conversation_id,
    ]

    total = (
        db.scalar(
            select(func.count(Message.id)).where(*filters)
        )
        or 0
    )

    messages = list(
        db.scalars(
            select(Message)
            .where(*filters)
            .order_by(
                Message.created_at,
                Message.id,
            )
            .limit(limit)
            .offset(offset)
        ).all()
    )

    return messages, total


def update_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
    changes: dict[str, str],
) -> Conversation:
    """Allow only the conversation creator to update its metadata."""

    try:
        _require_membership(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
        )

        conversation = _get_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=actor_id,
            lock=True,
        )

        if conversation.created_by != actor_id:
            raise ConversationPermissionError(
                "Only the conversation creator can manage this conversation."
            )

        for field, value in changes.items():
            setattr(conversation, field, value)

        db.commit()
        db.refresh(conversation)

        logger.info(
            "Conversation updated: workspace_id=%s conversation_id=%s actor_id=%s",
            workspace_id,
            conversation_id,
            actor_id,
        )

        return conversation

    except Exception:
        db.rollback()

        logger.exception(
            "Conversation update failed: workspace_id=%s conversation_id=%s",
            workspace_id,
            conversation_id,
        )

        raise


def archive_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
) -> Conversation:
    """Archive a conversation; repeated archive requests are idempotent."""

    try:
        _require_membership(
            db,
            workspace_id=workspace_id,
            actor_id=actor_id,
        )

        conversation = _get_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=actor_id,
            lock=True,
        )

        if conversation.created_by != actor_id:
            raise ConversationPermissionError(
                "Only the conversation creator can archive this conversation."
            )

        conversation.is_archived = True

        db.commit()
        db.refresh(conversation)

        logger.info(
            "Conversation archived: workspace_id=%s conversation_id=%s actor_id=%s",
            workspace_id,
            conversation_id,
            actor_id,
        )

        return conversation

    except Exception:
        db.rollback()

        logger.exception(
            "Conversation archival failed: workspace_id=%s conversation_id=%s",
            workspace_id,
            conversation_id,
        )

        raise