
import logging
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.modules.documents.schemas import (
    DocumentDeleteResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.modules.documents.service import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    DocumentPermissionError,
    InvalidDocumentFilenameError,
    delete_workspace_document,
    get_workspace_document,
    list_workspace_documents,
    upload_document,
)
from app.modules.documents.storage import (
    DocumentStorageError,
    DocumentTooLargeError,
    InvalidPDFError,
)
from app.modules.workspaces.dependencies import get_workspace_membership
from app.modules.workspaces.models import WorkspaceMember

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents",
    tags=["Documents"],
)


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_endpoint(
    workspace_id: UUID,
    file: Annotated[UploadFile, File(...)],
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentUploadResponse:
    """Upload a PDF document into a workspace."""

    try:
        document = await upload_document(
            db,
            workspace_id=workspace_id,
            uploaded_by=membership.user_id,
            upload_file=file,
            storage_dir=settings.document_storage_dir,
            max_size_bytes=settings.document_max_size_bytes,
        )

        return DocumentUploadResponse(
            id=document.id,
            workspace_id=document.workspace_id,
            original_filename=document.original_filename,
            content_type=document.content_type,
            file_size_bytes=document.file_size_bytes,
            sha256=document.sha256,
            status=document.status,
            chunk_count=document.chunk_count,
            created_at=document.created_at,
        )

    except DocumentAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "existing_document_id": str(exc.document_id),
            },
        ) from exc

    except DocumentTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc

    except (InvalidPDFError, InvalidDocumentFilenameError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    except DocumentStorageError as exc:
        logger.exception(
            "Document storage failed for workspace_id=%s",
            workspace_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to store the uploaded document.",
        ) from exc


@router.get(
    "",
    response_model=DocumentListResponse,
    status_code=status.HTTP_200_OK,
)
def list_documents_endpoint(
    workspace_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentListResponse:
    """List documents belonging to a workspace."""

    documents, total = list_workspace_documents(
        db,
        workspace_id=workspace_id,
        page=page,
        page_size=page_size,
    )

    return DocumentListResponse(
        items=[
            DocumentResponse.model_validate(document)
            for document in documents
        ],
        total=total,
    )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK,
)
def get_document_endpoint(
    workspace_id: UUID,
    document_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentResponse:
    """Retrieve document metadata within a workspace."""

    try:
        document = get_workspace_document(
            db,
            workspace_id=workspace_id,
            document_id=document_id,
        )

        return DocumentResponse.model_validate(document)

    except DocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{document_id}",
    response_model=DocumentDeleteResponse,
    status_code=status.HTTP_200_OK,
)
async def delete_document_endpoint(
    workspace_id: UUID,
    document_id: UUID,
    membership: Annotated[
        WorkspaceMember,
        Depends(get_workspace_membership),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentDeleteResponse:
    """Delete a document and its associated chunks."""

    try:
        deleted_document_id = await delete_workspace_document(
            db,
            workspace_id=workspace_id,
            document_id=document_id,
            requesting_user_id=membership.user_id,
            requesting_user_role=membership.role,
            storage_dir=settings.document_storage_dir,
        )

        return DocumentDeleteResponse(id=deleted_document_id)

    except DocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except DocumentPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    except DocumentStorageError as exc:
        logger.exception(
            "Document storage operation failed: "
            "workspace_id=%s document_id=%s",
            workspace_id,
            document_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete the document storage operation.",
        ) from exc

    except Exception as exc:
        logger.exception(
            "Document deletion failed: "
            "workspace_id=%s document_id=%s",
            workspace_id,
            document_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the document.",
        ) from exc
