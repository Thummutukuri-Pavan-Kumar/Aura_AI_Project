import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import AppMetadata
from app.modules.metadata.service import create_metadata


def test_create_metadata_commits_transaction(
    db_session: Session,
) -> None:
    """Verify the service commits a metadata record."""

    metadata = create_metadata(
        db=db_session,
        key="service_test_key",
        value="Created through service",
    )

    assert metadata.id is not None
    assert metadata.key == "service_test_key"
    assert metadata.value == "Created through service"


def test_create_metadata_rolls_back_on_integrity_error(
    db_session: Session,
) -> None:
    """Verify the service rolls back after an integrity violation."""

    db_session.add(
        AppMetadata(
            key="duplicate_service_key",
            value="Existing record",
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        create_metadata(
            db=db_session,
            key="duplicate_service_key",
            value="Duplicate record",
        )

    assert not db_session.in_transaction()
