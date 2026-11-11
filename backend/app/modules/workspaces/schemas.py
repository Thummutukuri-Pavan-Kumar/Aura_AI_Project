from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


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


class AddWorkspaceMemberRequest(BaseModel):
    """Validate a request to add an existing user to a workspace."""

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UpdateWorkspaceMemberRoleRequest(BaseModel):
    """Validate a workspace member role update."""

    role: str = Field(min_length=1, max_length=20)

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: str) -> str:
        normalized_role = value.strip().lower()

        if normalized_role not in {"admin", "member"}:
            raise ValueError("Role must be either 'admin' or 'member'.")

        return normalized_role
