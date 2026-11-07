from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.models import AppMetadata


def create_metadata(
    db: Session,
    key: str,
    value: str,
) -> AppMetadata:
    """Create metadata using a service-owned transaction."""

    metadata = AppMetadata(
        key=key,
        value=value,
    )

    try:
        db.add(metadata)
        db.flush()
        db.refresh(metadata)
        db.commit()

        return metadata

    except SQLAlchemyError:
        db.rollback()
        raise
