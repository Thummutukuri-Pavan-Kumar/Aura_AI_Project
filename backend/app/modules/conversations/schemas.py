
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

ConversationVisibility = Literal["private", "workspace"]


class ConversationCreateRequest(BaseModel):
    """Validate a new conversation."""

    title: str = Field(default="New conversation", min_length=1, max_length=200)
    visibility: ConversationVisibility = "private"

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Conversation title cannot be blank.")

        return normalized


class ConversationUpdateRequest(BaseModel):
    """Validate creator-managed conversation updates."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    visibility: ConversationVisibility | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return value

        normalized = value.strip()

        if not normalized:
            raise ValueError("Conversation title cannot be blank.")

        return normalized

    @model_validator(mode="after")
    def validate_update(self) -> "ConversationUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Conversation title cannot be null.")

        if "visibility" in self.model_fields_set and self.visibility is None:
            raise ValueError("Conversation visibility cannot be null.")

        return self


class ConversationResponse(BaseModel):
    """Public conversation representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    created_by: UUID
    title: str
    visibility: ConversationVisibility
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    """Paginated conversation collection."""

    items: list[ConversationResponse]
    total: int


class MessageResponse(BaseModel):
    """Read-only message representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant", "tool"]
    content: str
    provider: str | None
    model: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    tool_name: str | None
    created_at: datetime


class MessageListResponse(BaseModel):
    """Paginated chronological message history."""

    items: list[MessageResponse]
    total: int


class ChatMessageCreateRequest(BaseModel):
    """Validate a new user message submitted for AI generation."""

    content: str = Field(min_length=1, max_length=20_000)

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Message content cannot be blank.")

        return normalized

class ChatSourceResponse(BaseModel):
    """Represent a document excerpt used to answer a chat question."""

    document_id: UUID
    document_name: str
    chunk_id: UUID
    page_start: int | None
    page_end: int | None
    similarity: float = Field(ge=-1.0, le=1.0)

class ChatResponse(BaseModel):
    """Represent one completed user-assistant chat turn."""

    user_message: MessageResponse
    assistant_message: MessageResponse
    sources: list[ChatSourceResponse] = Field(default_factory=list)
