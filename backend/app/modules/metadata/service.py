from sqlalchemy import func, select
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


def list_metadata(
    db: Session,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[AppMetadata], int]:
    """Return paginated metadata records and total count."""

    total = db.scalar(select(func.count()).select_from(AppMetadata)) or 0

    statement = (
        select(AppMetadata).order_by(AppMetadata.id.asc()).limit(limit).offset(offset)
    )

    records = list(db.scalars(statement).all())

    return records, total


def get_metadata_by_id(
    db: Session,
    metadata_id: int,
) -> AppMetadata | None:
    """Retrieve metadata by its primary key."""

    return db.get(AppMetadata, metadata_id)


def update_metadata(
    db: Session,
    metadata_id: int,
    updates: dict[str, str],
) -> AppMetadata | None:
    """Update an existing metadata record."""

    metadata = db.get(AppMetadata, metadata_id)

    if metadata is None:
        return None

    try:
        for field, value in updates.items():
            setattr(metadata, field, value)

        db.flush()
        db.refresh(metadata)
        db.commit()

        return metadata

    except SQLAlchemyError:
        db.rollback()
        raise


def delete_metadata(
    db: Session,
    metadata_id: int,
) -> bool:
    """Delete an existing metadata record."""

    metadata = db.get(AppMetadata, metadata_id)

    if metadata is None:
        return False

    try:
        db.delete(metadata)
        db.commit()
        return True

    except SQLAlchemyError:
        db.rollback()
        raise
