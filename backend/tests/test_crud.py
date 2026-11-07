import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import AppMetadata


def test_create_metadata(db_session: Session) -> None:
    """Verify that a metadata record can be created."""

    metadata = AppMetadata(
        key="project_name",
        value="AURA AI",
    )

    db_session.add(metadata)
    db_session.flush()

    assert metadata.id is not None
    assert metadata.key == "project_name"
    assert metadata.value == "AURA AI"


def test_read_metadata(db_session: Session) -> None:
    """Verify that a metadata record can be retrieved."""

    metadata = AppMetadata(
        key="application_version",
        value="0.1.0",
    )

    db_session.add(metadata)
    db_session.flush()

    saved_metadata = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "application_version")
    )

    assert saved_metadata is not None
    assert saved_metadata.value == "0.1.0"


def test_update_metadata(db_session: Session) -> None:
    """Verify that a metadata record can be updated."""

    metadata = AppMetadata(
        key="application_name",
        value="Old AURA",
    )

    db_session.add(metadata)
    db_session.flush()

    metadata.value = "AURA AI"

    db_session.flush()

    updated_metadata = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "application_name")
    )

    assert updated_metadata is not None
    assert updated_metadata.value == "AURA AI"


def test_delete_metadata(db_session: Session) -> None:
    """Verify that a metadata record can be deleted."""

    metadata = AppMetadata(
        key="temporary_record",
        value="This record will be deleted",
    )

    db_session.add(metadata)
    db_session.flush()

    db_session.delete(metadata)
    db_session.flush()

    deleted_metadata = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "temporary_record")
    )

    assert deleted_metadata is None


def test_duplicate_metadata_key_raises_integrity_error(
    db_session: Session,
) -> None:
    """Verify duplicate keys are rejected and session recovers."""

    first_record = AppMetadata(
        key="unique_test_key",
        value="First record",
    )

    second_record = AppMetadata(
        key="unique_test_key",
        value="Second record",
    )

    db_session.add(first_record)
    db_session.flush()

    db_session.add(second_record)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()

    remaining_record = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "unique_test_key")
    )

    assert remaining_record is None

    recovery_record = AppMetadata(
        key="recovery_test_key",
        value="Session recovered",
    )

    db_session.add(recovery_record)
    db_session.flush()

    assert recovery_record.id is not None
