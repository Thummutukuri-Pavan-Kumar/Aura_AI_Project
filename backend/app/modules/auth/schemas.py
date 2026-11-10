import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)


class UserRegistrationRequest(BaseModel):
    """Validate a new user registration request."""

    email: EmailStr
    password: str = Field(
        min_length=12,
        max_length=128,
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses for consistent account lookup."""

        return str(value).strip().lower()


class RegisteredUserResponse(BaseModel):
    """Expose safe user information after registration."""

    id: uuid.UUID
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RegisteredWorkspaceResponse(BaseModel):
    """Expose the personal workspace created during registration."""

    id: uuid.UUID
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserRegistrationResponse(BaseModel):
    """Return the newly registered user and personal workspace."""

    user: RegisteredUserResponse
    workspace: RegisteredWorkspaceResponse
