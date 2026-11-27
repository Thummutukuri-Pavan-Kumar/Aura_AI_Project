
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.outbox.dispatcher import (
    DispatchResult,
    dispatch_pending_events,
)
from app.modules.outbox.models import OutboxEvent


class FakePublisher:
    """Simulate a message broker without external dependencies."""

    def __init__(self) -> None:
        self.published_events: list[UUID] = []
        self.failed_event_ids: set[UUID] = set()

    def publish(
        self,
        *,
        event_type: str,
        payload: dict,
        event_id: UUID,
    ) -> None:
        if event_id in self.failed_event_ids:
            raise RuntimeError("Simulated publisher failure.")

        self.published_events.append(event_id)


def create_outbox_event(
    db_session: Session,
    *,
    event_type: str = "document.process",
) -> OutboxEvent:
    """Create a pending outbox event for testing."""

    event = OutboxEvent(
        event_type=event_type,
        aggregate_type="document",
        aggregate_id=UUID(
            "12345678-1234-5678-1234-567812345678"
        ),
        idempotency_key=f"test:{uuid4()}",
        payload={
            "document_id": "12345678-1234-5678-1234-567812345678",
            "workspace_id": "87654321-4321-8765-4321-876543218765",
        },
    )

    db_session.add(event)
    db_session.flush()

    return event


def test_dispatch_publishes_pending_events(
    db_session: Session,
):
    publisher = FakePublisher()
    event = create_outbox_event(db_session)

    result = dispatch_pending_events(
        db_session,
        publisher,
    )

    assert result == DispatchResult(
        claimed=1,
        published=1,
        failed=0,
    )

    db_session.refresh(event)

    assert event.status == "published"
    assert event.attempts == 1
    assert event.published_at is not None
    assert event.last_error is None
    assert publisher.published_events == [event.id]


def test_dispatch_keeps_failed_events_pending(
    db_session: Session,
):
    publisher = FakePublisher()
    event = create_outbox_event(db_session)

    publisher.failed_event_ids.add(event.id)

    result = dispatch_pending_events(
        db_session,
        publisher,
    )

    db_session.refresh(event)

    assert result == DispatchResult(
        claimed=1,
        published=0,
        failed=1,
    )

    assert event.status == "pending"
    assert event.attempts == 1
    assert event.published_at is None
    assert "Simulated publisher failure" in event.last_error
    assert event.available_at > datetime.now(UTC)


def test_dispatch_continues_after_individual_publish_failure(
    db_session: Session,
):
    publisher = FakePublisher()

    first_event = create_outbox_event(db_session)
    second_event = create_outbox_event(db_session)

    publisher.failed_event_ids.add(first_event.id)

    result = dispatch_pending_events(
        db_session,
        publisher,
    )

    db_session.refresh(first_event)
    db_session.refresh(second_event)

    assert result.claimed == 2
    assert result.published == 1
    assert result.failed == 1

    assert first_event.status == "pending"
    assert second_event.status == "published"


def test_dispatch_respects_batch_limit(
    db_session: Session,
):
    publisher = FakePublisher()

    for _ in range(3):
        create_outbox_event(db_session)

    result = dispatch_pending_events(
        db_session,
        publisher,
        batch_size=2,
    )

    assert result.claimed == 2
    assert result.published == 2

    remaining_events = db_session.scalars(
        select(OutboxEvent).where(
            OutboxEvent.status == "pending",
        )
    ).all()

    assert len(remaining_events) == 1


def test_dispatch_returns_zero_when_no_events_exist(
    db_session: Session,
):
    publisher = FakePublisher()

    result = dispatch_pending_events(
        db_session,
        publisher,
    )

    assert result == DispatchResult(
        claimed=0,
        published=0,
        failed=0,
    )

    assert publisher.published_events == []


@pytest.mark.parametrize(
    ("configuration", "message"),
    [
        (
            {"batch_size": 0},
            "batch_size",
        ),
        (
            {"batch_size": -1},
            "batch_size",
        ),
        (
            {"base_retry_seconds": 0},
            "base_retry_seconds",
        ),
        (
            {"max_retry_seconds": 1},
            "max_retry_seconds",
        ),
    ],
)
def test_dispatch_rejects_invalid_configuration(
    db_session: Session,
    configuration: dict,
    message: str,
):
    with pytest.raises(ValueError, match=message):
        dispatch_pending_events(
            db_session,
            FakePublisher(),
            **configuration,
        )


def test_dispatch_applies_exponential_retry_backoff(
    db_session: Session,
):
    publisher = FakePublisher()
    event = create_outbox_event(db_session)

    publisher.failed_event_ids.add(event.id)

    first_result = dispatch_pending_events(
        db_session,
        publisher,
        base_retry_seconds=2,
        max_retry_seconds=30,
    )

    assert first_result.failed == 1

    db_session.refresh(event)

    assert event.attempts == 1
    first_retry_time = event.available_at

    # Make the event eligible for its second attempt.
    event.available_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()

    second_result = dispatch_pending_events(
        db_session,
        publisher,
        base_retry_seconds=2,
        max_retry_seconds=30,
    )

    assert second_result.failed == 1

    db_session.refresh(event)

    assert event.attempts == 2
    assert event.available_at > first_retry_time

def test_dispatch_skips_events_scheduled_for_future(
    db_session: Session,
):
    publisher = FakePublisher()

    event = create_outbox_event(db_session)
    event.available_at = datetime.now(UTC) + timedelta(hours=1)
    db_session.flush()

    result = dispatch_pending_events(
        db_session,
        publisher,
    )

    assert result == DispatchResult(
        claimed=0,
        published=0,
        failed=0,
    )

    assert publisher.published_events == []
    assert event.status == "pending"


def test_dispatch_rolls_back_when_database_commit_fails(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    from sqlalchemy.orm import Session as SQLAlchemySession

    publisher = FakePublisher()
    event = create_outbox_event(db_session)

    event_id = event.id

    # Persist the test event before simulating dispatcher failure.
    db_session.commit()

    original_commit = SQLAlchemySession.commit

    def fail_commit(self: SQLAlchemySession) -> None:
        raise RuntimeError("Simulated dispatcher commit failure.")

    monkeypatch.setattr(SQLAlchemySession, "commit", fail_commit)

    with pytest.raises(
        RuntimeError,
        match="Simulated dispatcher commit failure",
    ):
        dispatch_pending_events(
            db_session,
            publisher,
        )

    monkeypatch.setattr(
        SQLAlchemySession,
        "commit",
        original_commit,
    )

    persisted_event = db_session.scalar(
        select(OutboxEvent).where(
            OutboxEvent.id == event_id,
        )
    )

    assert persisted_event is not None
    assert persisted_event.status == "pending"
    assert persisted_event.attempts == 0
    assert persisted_event.published_at is None

    # The publisher may have received the event even though
    # the database transaction failed. This is at-least-once delivery.
    assert publisher.published_events == [event_id]


def test_dispatch_caps_exponential_retry_delay(
    db_session: Session,
):
    publisher = FakePublisher()
    event = create_outbox_event(db_session)

    publisher.failed_event_ids.add(event.id)

    event.attempts = 10
    event.available_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.flush()

    before_dispatch = db_session.scalar(select(func.now()))

    result = dispatch_pending_events(
        db_session,
        publisher,
        base_retry_seconds=2,
        max_retry_seconds=30,
    )

    after_dispatch = db_session.scalar(select(func.now()))

    db_session.refresh(event)

    assert result.failed == 1
    assert event.attempts == 11

    expected_minimum = before_dispatch + timedelta(seconds=30)
    expected_maximum = after_dispatch + timedelta(seconds=30)

    assert expected_minimum <= event.available_at <= expected_maximum
