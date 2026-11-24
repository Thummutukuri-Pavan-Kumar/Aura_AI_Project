
import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.llm.schemas import LLMMessage, LLMRequest, LLMResponse
from app.modules.conversations import service as conversation_service
from app.modules.conversations.models import Conversation, Message

logger = logging.getLogger(__name__)

CHAT_HISTORY_LIMIT = 20

CHAT_INSTRUCTIONS = (
    "You are AURA AI, a helpful and reliable personal AI assistant. "
    "Answer clearly and accurately. Be transparent about uncertainty. "
    "Do not claim to have performed external actions or accessed private "
    "data unless an authorized tool has actually provided that capability."
)


class ConversationArchivedError(Exception):
    """Raised when a chat is attempted in an archived conversation."""


def _get_locked_conversation(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
) -> Conversation:
    """Authorize the actor and lock the requested conversation row."""

    # Reuse the established workspace and privacy authorization policy.
    conversation_service.get_conversation(
        db,
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        actor_id=actor_id,
    )

    conversation = db.scalar(
        select(Conversation)
        .where(
            Conversation.id == conversation_id,
            Conversation.workspace_id == workspace_id,
        )
        .with_for_update()
    )

    if conversation is None:
        raise conversation_service.ConversationNotFoundError(
            "Conversation not found."
        )

    # Recheck authorization after obtaining the conversation lock.
    conversation_service.get_conversation(
        db,
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        actor_id=actor_id,
    )

    if conversation.is_archived:
        raise ConversationArchivedError(
            "Archived conversations cannot receive new messages."
        )

    return conversation


def prepare_chat(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
    content: str,
) -> tuple[Message, LLMRequest]:
    """Persist the user message and prepare bounded model context.

    The user message is committed before the external provider is called.
    This deliberately prevents an LLM network request from holding a
    database transaction open.
    """

    try:
        _get_locked_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=actor_id,
        )

        previous_messages = list(
            db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.message_number.desc())
                .limit(CHAT_HISTORY_LIMIT)
            ).all()
        )

        previous_messages.reverse()

        history = [
            LLMMessage(
                role=message.role,
                content=message.content,
            )
            for message in previous_messages
            if message.role in {"user", "assistant"}
        ]

        user_message = Message(
            conversation_id=conversation_id,
            role="user",
            content=content,
        )

        db.add(user_message)

        conversation = db.get(Conversation, conversation_id)
        if conversation is None:
            raise conversation_service.ConversationNotFoundError(
                "Conversation not found."
            )

        conversation.updated_at = func.now()

        db.commit()
        db.refresh(user_message)

        history.append(
            LLMMessage(
                role="user",
                content=user_message.content,
            )
        )

        request = LLMRequest(
            messages=history,
            instructions=CHAT_INSTRUCTIONS,
        )

        logger.info(
            "User message persisted: conversation_id=%s message_id=%s",
            conversation_id,
            user_message.id,
        )

        return user_message, request

    except Exception:
        db.rollback()
        logger.exception(
            "Chat preparation failed: conversation_id=%s actor_id=%s",
            conversation_id,
            actor_id,
        )
        raise


def complete_chat(
    db: Session,
    *,
    workspace_id: UUID,
    conversation_id: UUID,
    actor_id: UUID,
    response: LLMResponse,
) -> Message:
    """Persist the assistant response after rechecking authorization."""

    try:
        _get_locked_conversation(
            db,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            actor_id=actor_id,
        )

        assistant_message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=response.content,
            provider=response.provider,
            model=response.model,
            prompt_tokens=response.input_tokens,
            completion_tokens=response.output_tokens,
        )

        db.add(assistant_message)

        conversation = db.get(Conversation, conversation_id)
        if conversation is None:
            raise conversation_service.ConversationNotFoundError(
                "Conversation not found."
            )

        conversation.updated_at = func.now()

        db.commit()
        db.refresh(assistant_message)

        logger.info(
            "Assistant message persisted: conversation_id=%s message_id=%s "
            "provider=%s model=%s",
            conversation_id,
            assistant_message.id,
            response.provider,
            response.model,
        )

        return assistant_message

    except Exception:
        db.rollback()
        logger.exception(
            "Assistant message persistence failed: "
            "conversation_id=%s actor_id=%s",
            conversation_id,
            actor_id,
        )
        raise
