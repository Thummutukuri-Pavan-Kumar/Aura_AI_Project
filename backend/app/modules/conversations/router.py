
import logging
from typing import Annotated
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.embeddings.base import EmbeddingProvider
from app.embeddings.dependencies import get_embedding_provider
from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
    EmbeddingConfigurationError,
    EmbeddingConnectionError,
    EmbeddingError,
    EmbeddingProviderError,
    EmbeddingProviderRequestError,
    EmbeddingRateLimitError,
    EmbeddingResponseError,
    EmbeddingTimeoutError,
)
from app.llm.base import LLMProvider
from app.llm.context import ContextWindowExceededError
from app.llm.dependencies import get_llm_provider
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMConnectionError,
    LLMEmptyResponseError,
    LLMError,
    LLMProviderError,
    LLMProviderRequestError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.conversations import chat_service, service
from app.modules.conversations.locking import (
    ChatTurnInProgressError,
    acquire_conversation_turn_lock,
)
from app.modules.conversations.schemas import (
    ChatMessageCreateRequest,
    ChatResponse,
    ChatSourceResponse,
    ConversationCreateRequest,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdateRequest,
    MessageListResponse,
)
from app.modules.retrieval.service import retrieve_relevant_chunks
from app.modules.users.models import User
from app.modules.workspaces.dependencies import get_workspace_membership
from app.modules.workspaces.models import WorkspaceMember

logger = logging.getLogger(__name__)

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



def _raise_chat_http_exception(exc: LLMError) -> None:
    """Translate provider failures into safe client-facing HTTP errors."""

    if isinstance(exc, LLMTimeoutError):
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI service did not respond in time. Please retry.",
        ) from exc

    if isinstance(exc, LLMQuotaExceededError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The AI service usage quota has been exhausted. "
                "Please try again later."
            ),
        ) from exc

    if isinstance(exc, LLMRateLimitError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is temporarily busy. Please retry later.",
        ) from exc

    if isinstance(exc, LLMConfigurationError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is not configured.",
        ) from exc

    if isinstance(
        exc,
        (
            LLMAuthenticationError,
            LLMConnectionError,
            LLMProviderRequestError,
            LLMProviderError,
            LLMEmptyResponseError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service could not complete your request.",
        ) from exc

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="An AI generation error occurred.",
    ) from exc

def _raise_embedding_http_exception(exc: EmbeddingError) -> None:
    """Translate embedding provider failures into safe HTTP errors."""

    if isinstance(exc, EmbeddingTimeoutError):
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The embedding service did not respond in time.",
        ) from exc

    if isinstance(
        exc,
        (
            EmbeddingConfigurationError,
            EmbeddingRateLimitError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The embedding service is temporarily unavailable.",
        ) from exc

    if isinstance(
        exc,
        (
            EmbeddingAuthenticationError,
            EmbeddingConnectionError,
            EmbeddingProviderRequestError,
            EmbeddingProviderError,
            EmbeddingResponseError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The embedding service could not process your request.",
        ) from exc

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="An embedding error occurred.",
    ) from exc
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

        return ConversationListResponse(items=items, total=total)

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

        return MessageListResponse(items=items, total=total)

    except Exception as exc:
        _raise_conversation_http_exception(exc)

@router.post(
    "/{conversation_id}/messages",
    response_model=ChatResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    workspace_id: UUID,
    conversation_id: UUID,
    payload: ChatMessageCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    _membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    embedding_provider: Annotated[
        EmbeddingProvider,
        Depends(get_embedding_provider),
    ],
) -> ChatResponse:
    """Generate a workspace-grounded assistant response."""

    try:
        with acquire_conversation_turn_lock(
            db.get_bind(),
            conversation_id,
        ):
            # Authorize before calling external AI services.
            conversation = service.get_conversation(
                db,
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                actor_id=current_user.id,
            )

            if conversation.is_archived:
                raise chat_service.ConversationArchivedError(
                    "Archived conversations cannot receive new messages."
                )

            # End the authorization read transaction before the
            # potentially slow embedding API request.
            db.rollback()

            embedding_response = anyio.from_thread.run(
                embedding_provider.embed,
                [payload.content],
            )

            if len(embedding_response.embeddings) != 1:
                raise EmbeddingResponseError(
                    "Embedding provider returned an unexpected "
                    "number of embeddings."
                )

            retrieved_chunks = retrieve_relevant_chunks(
                db,
                workspace_id=workspace_id,
                query_embedding=embedding_response.embeddings[0],
            )

            user_message, llm_request, selected_chunks = (
                chat_service.prepare_chat(
                    db,
                    workspace_id=workspace_id,
                    conversation_id=conversation_id,
                    actor_id=current_user.id,
                    content=payload.content,
                    retrieved_chunks=retrieved_chunks,
                )
            )

            response = anyio.from_thread.run(
                provider.generate,
                llm_request,
            )

            assistant_message = chat_service.complete_chat(
                db,
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                actor_id=current_user.id,
                response=response,
            )

        return ChatResponse(
            user_message=user_message,
            assistant_message=assistant_message,
            sources=[
                ChatSourceResponse(
                    document_id=chunk.document_id,
                    document_name=chunk.filename,
                    chunk_id=chunk.chunk_id,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    similarity=chunk.similarity,
                )
                for chunk in selected_chunks
            ],
        )

    except ChatTurnInProgressError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This conversation is currently processing another "
                "message. Please retry shortly."
            ),
        ) from exc

    except ContextWindowExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc

    except chat_service.ConversationArchivedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except (
        service.ConversationWorkspaceNotFoundError,
        service.ConversationNotFoundError,
        service.ConversationPermissionError,
    ) as exc:
        _raise_conversation_http_exception(exc)

    except EmbeddingError as exc:
        logger.exception(
            "Chat embedding failed: workspace_id=%s conversation_id=%s",
            workspace_id,
            conversation_id,
        )
        _raise_embedding_http_exception(exc)

    except LLMError as exc:
        logger.exception(
            "Chat generation failed: workspace_id=%s conversation_id=%s",
            workspace_id,
            conversation_id,
        )
        _raise_chat_http_exception(exc)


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
