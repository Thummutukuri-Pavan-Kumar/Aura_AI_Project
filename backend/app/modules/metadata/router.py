from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.metadata.schemas import (
    MetadataCreate,
    MetadataListResponse,
    MetadataResponse,
    MetadataUpdate,
)
from app.modules.metadata.service import (
    create_metadata,
    delete_metadata,
    get_metadata_by_id,
    list_metadata,
    update_metadata,
)

router = APIRouter(
    prefix="/metadata",
    tags=["Metadata"],
)


@router.post(
    "",
    response_model=MetadataResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_metadata_endpoint(
    payload: MetadataCreate,
    db: Session = Depends(get_db),
) -> MetadataResponse:
    """Create a metadata record."""

    metadata = create_metadata(
        db=db,
        key=payload.key,
        value=payload.value,
    )

    return MetadataResponse.model_validate(metadata)


@router.get(
    "",
    response_model=MetadataListResponse,
)
def list_metadata_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> MetadataListResponse:
    """List metadata with pagination."""

    records, total = list_metadata(
        db=db,
        limit=limit,
        offset=offset,
    )

    return MetadataListResponse(
        items=[MetadataResponse.model_validate(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{metadata_id}",
    response_model=MetadataResponse,
)
def get_metadata_endpoint(
    metadata_id: int,
    db: Session = Depends(get_db),
) -> MetadataResponse:
    """Retrieve metadata by ID."""

    metadata = get_metadata_by_id(
        db=db,
        metadata_id=metadata_id,
    )

    if metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Metadata not found.",
        )

    return MetadataResponse.model_validate(metadata)


@router.patch("/{metadata_id}", response_model=MetadataResponse)
def update_metadata_endpoint(
    metadata_id: int,
    payload: MetadataUpdate,
    db: Session = Depends(get_db),
) -> MetadataResponse:
    """Update an existing metadata record."""

    metadata = update_metadata(
        db,
        metadata_id,
        payload.model_dump(exclude_unset=True),
    )

    if metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Metadata not found.",
        )

    return MetadataResponse.model_validate(metadata)


@router.delete("/{metadata_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_metadata_endpoint(
    metadata_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete an existing metadata record."""

    deleted = delete_metadata(db, metadata_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Metadata not found.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
