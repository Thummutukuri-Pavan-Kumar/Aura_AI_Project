from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProjectCreateRequest(BaseModel):
    """Validate project creation input."""

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10_000)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> object:
        if value is None:
            raise ValueError("Project name cannot be null.")

        if isinstance(value, str):
            normalized = value.strip()
            if not normalized:
                raise ValueError("Project name cannot be empty.")
            return normalized

        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class ProjectUpdateRequest(BaseModel):
    """Validate partial project updates."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10_000)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> object:
        if value is None:
            raise ValueError("Project name cannot be null.")

        if isinstance(value, str):
            normalized = value.strip()

            if not normalized:
                raise ValueError("Project name cannot be empty.")

            return normalized

        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_update_fields(self) -> "ProjectUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        return self


class ProjectResponse(BaseModel):
    """Return project information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    created_by: UUID
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    """Return a paginated project list."""

    items: list[ProjectResponse]
    total: int
