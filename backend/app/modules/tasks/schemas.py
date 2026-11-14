from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TaskStatus = Literal[
    "todo",
    "in_progress",
    "blocked",
    "completed",
]

TaskPriority = Literal[
    "low",
    "medium",
    "high",
    "urgent",
]


class TaskCreateRequest(BaseModel):
    """Validate incoming task creation requests."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    assigned_to: UUID | None = None
    due_date: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> object:
        if value is None:
            raise ValueError("Task title cannot be null.")

        if isinstance(value, str):
            normalized = value.strip()

            if not normalized:
                raise ValueError("Task title cannot be empty.")

            return normalized

        return value

    @field_validator("description")
    @classmethod
    def normalize_description(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class TaskUpdateRequest(BaseModel):
    """Validate partial task update requests."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assigned_to: UUID | None = None
    due_date: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> object:
        if value is None:
            raise ValueError("Task title cannot be null.")

        if isinstance(value, str):
            normalized = value.strip()

            if not normalized:
                raise ValueError("Task title cannot be empty.")

            return normalized

        return value

    @field_validator("description")
    @classmethod
    def normalize_description(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_update_payload(self) -> "TaskUpdateRequest":
        """Reject empty updates and explicit nulls for required fields."""

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("Task status cannot be null.")

        if "priority" in self.model_fields_set and self.priority is None:
            raise ValueError("Task priority cannot be null.")

        return self


class TaskResponse(BaseModel):
    """Represent a task returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    description: str | None
    status: str
    priority: str
    assigned_to: UUID | None
    created_by: UUID
    due_date: datetime | None
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    """Represent a paginated task collection."""

    items: list[TaskResponse]
    total: int
