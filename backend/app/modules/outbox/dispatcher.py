
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.outbox.models import OutboxEvent


class EventPublisher(Protocol):
    """Define the interface for publishing outbox events."""

    def publish(
        self,
        *,
        event_type: str,
        payload: Mapping[str, Any],
        event_id: UUID,
    ) -> None:
        """Publish an event to the configured message broker."""
        ...


@dataclass(frozen=True, slots=True)
class DispatchResult:
    """Summarize the outcome of one dispatch operation."""

    claimed: int
    published: int
    failed: int


def dispatch_pending_events(
    db: Session,
    publisher: EventPublisher,
    *,
    batch_size: int = 100,
    base_retry_seconds: int = 2,
    max_retry_seconds: int = 300,
) -> DispatchResult:
    """Publish pending events and persist their dispatch outcomes."""

    if batch_size < 1:
        raise ValueError("batch_size must be greater than zero.")

    if base_retry_seconds < 1:
        raise ValueError("base_retry_seconds must be greater than zero.")

    if max_retry_seconds < base_retry_seconds:
        raise ValueError(
            "max_retry_seconds must be greater than or equal "
            "to base_retry_seconds."
        )

    now = db.scalar(select(func.now()))

    if now is None:
        raise RuntimeError("Could not retrieve the database timestamp.")

    statement = (
        select(OutboxEvent)
        .where(
            OutboxEvent.status == "pending",
            OutboxEvent.available_at <= now,
        )
        .order_by(
            OutboxEvent.created_at,
            OutboxEvent.id,
        )
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )

    events = db.scalars(statement).all()

    published = 0
    failed = 0

    try:
        for event in events:
            event.attempts += 1

            try:
                publisher.publish(
                    event_type=event.event_type,
                    payload=event.payload,
                    event_id=event.id,
                )
            except Exception as exc:
                exponent = min(event.attempts - 1, 30)

                retry_delay = min(
                    base_retry_seconds * (2**exponent),
                    max_retry_seconds,
                )

                event.available_at = now + timedelta(
                    seconds=retry_delay,
                )
                event.last_error = f"{type(exc).__name__}: {exc}"

                failed += 1

            else:
                event.status = "published"
                event.published_at = now
                event.last_error = None

                published += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return DispatchResult(
        claimed=len(events),
        published=published,
        failed=failed,
    )
