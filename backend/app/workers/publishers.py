
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from celery import Celery

from app.workers.celery_app import celery_app

DOCUMENT_PROCESS_EVENT = "document.process"
DOCUMENT_PROCESS_TASK = "app.workers.tasks.process_document_task"
DOCUMENT_QUEUE = "aura"


def _parse_uuid(payload: Mapping[str, Any], field: str) -> UUID:
    """Read and validate a UUID field from an outbox payload."""

    value = payload.get(field)

    if not isinstance(value, (str, UUID)):
        raise ValueError(
            f"Outbox payload field '{field}' must be a UUID string."
        )

    try:
        return UUID(str(value))
    except ValueError as exc:
        raise ValueError(
            f"Outbox payload field '{field}' contains an invalid UUID."
        ) from exc


class CeleryEventPublisher:
    """Publish validated outbox events to the Celery broker."""

    def __init__(self, app: Celery | None = None) -> None:
        self._app = app or celery_app

    def publish(
        self,
        *,
        event_type: str,
        payload: Mapping[str, Any],
        event_id: UUID,
    ) -> None:
        """Send a supported outbox event to its Celery task."""

        if event_type != DOCUMENT_PROCESS_EVENT:
            raise ValueError(
                f"Unsupported outbox event type: {event_type}"
            )

        if not isinstance(payload, Mapping):
            raise ValueError("Outbox event payload must be a mapping.")

        if not isinstance(event_id, UUID):
            raise ValueError("Outbox event ID must be a UUID.")

        document_id = _parse_uuid(payload, "document_id")
        workspace_id = _parse_uuid(payload, "workspace_id")

        self._app.send_task(
            DOCUMENT_PROCESS_TASK,
            kwargs={
                "document_id": str(document_id),
                "workspace_id": str(workspace_id),
                "event_id": str(event_id),
            },
            task_id=str(event_id),
            queue=DOCUMENT_QUEUE,
        )
