import uuid
from datetime import datetime
from typing import Literal
from uuid import UUID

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


class UserLoginRequest(BaseModel):
    """Validate user login credentials."""

    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=128,
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses for consistent account lookup."""

        return str(value).strip().lower()
class GoogleLoginRequest(BaseModel):
    """Validate a Google Identity Services credential."""

    credential: str = Field(
        min_length=1,
        max_length=8192,
    )

class AccessTokenResponse(BaseModel):
    """Return a signed access token."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class CurrentUserResponse(BaseModel):
    """Return the authenticated user's public profile."""

    id: UUID
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
