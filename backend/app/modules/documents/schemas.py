
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DocumentStatus = Literal[
    "uploaded",
    "queued",
    "processing",
    "completed",
    "failed",
]


class DocumentUploadResponse(BaseModel):
    """Represent the result of a successful document upload."""

    id: UUID
    workspace_id: UUID
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256: str
    status: DocumentStatus
    chunk_count: int
    created_at: datetime


class DocumentResponse(BaseModel):
    """Represent document metadata returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    uploaded_by: UUID
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256: str
    status: DocumentStatus
    page_count: int | None
    chunk_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    """Represent a collection of documents."""

    items: list[DocumentResponse]
    total: int


class DocumentDeleteResponse(BaseModel):
    """Represent the result of a document deletion."""

    id: UUID
    message: str = Field(
        default="Document deleted successfully.",
        max_length=200,
    )
