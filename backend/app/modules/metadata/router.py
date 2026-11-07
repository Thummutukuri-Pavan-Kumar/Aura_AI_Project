from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.metadata.schemas import (
    MetadataCreate,
    MetadataResponse,
)
from app.modules.metadata.service import create_metadata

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
