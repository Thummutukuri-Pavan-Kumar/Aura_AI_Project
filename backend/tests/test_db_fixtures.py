from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import AppMetadata


def test_database_fixture_supports_commit(db_session: Session) -> None:
    """Verify that the test session can commit records."""

    record = AppMetadata(
        key="fixture_test",
        value="Testing transaction isolation",
    )

    db_session.add(record)
    db_session.commit()

    saved_record = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "fixture_test")
    )

    assert saved_record is not None
    assert saved_record.value == "Testing transaction isolation"


def test_database_fixture_rolls_back_previous_test(
    db_session: Session,
) -> None:
    """Verify that records from previous tests are rolled back."""

    saved_record = db_session.scalar(
        select(AppMetadata).where(AppMetadata.key == "fixture_test")
    )

    assert saved_record is None
