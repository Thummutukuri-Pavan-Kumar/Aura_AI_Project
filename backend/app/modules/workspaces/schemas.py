from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WorkspaceCreateRequest(BaseModel):
    """Validate workspace creation input."""

    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Workspace name cannot be empty.")
        return name


class WorkspaceUpdateRequest(BaseModel):
    """Validate workspace update input."""

    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Workspace name cannot be empty.")
        return name


class WorkspaceResponse(BaseModel):
    """Return workspace information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    owner_id: UUID
    created_at: datetime
    updated_at: datetime


class WorkspaceMemberResponse(BaseModel):
    """Return workspace membership information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    role: str
    joined_at: datetime
    email: str


class WorkspaceListResponse(BaseModel):
    """Return the authenticated user's workspaces."""

    items: list[WorkspaceResponse]
    total: int


class WorkspaceMemberListResponse(BaseModel):
    """Return workspace members."""

    items: list[WorkspaceMemberResponse]
    total: int
