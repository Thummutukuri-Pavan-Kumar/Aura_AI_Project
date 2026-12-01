
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.workers.publishers import (
    DOCUMENT_PROCESS_TASK,
    CeleryEventPublisher,
)


def create_valid_payload() -> dict[str, str]:
    return {
        "document_id": str(uuid4()),
        "workspace_id": str(uuid4()),
    }


def test_publisher_sends_document_event_to_celery():
    celery_app_mock = Mock()
    publisher = CeleryEventPublisher(app=celery_app_mock)

    payload = create_valid_payload()
    event_id = uuid4()

    publisher.publish(
        event_type="document.process",
        payload=payload,
        event_id=event_id,
    )

    celery_app_mock.send_task.assert_called_once_with(
        DOCUMENT_PROCESS_TASK,
        kwargs={
            "document_id": payload["document_id"],
            "workspace_id": payload["workspace_id"],
            "event_id": str(event_id),
        },
        task_id=str(event_id),
        queue="aura",
    )


def test_publisher_rejects_unsupported_event_type():
    publisher = CeleryEventPublisher(app=Mock())

    with pytest.raises(ValueError, match="Unsupported outbox event type"):
        publisher.publish(
            event_type="document.delete",
            payload=create_valid_payload(),
            event_id=uuid4(),
        )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"workspace_id": str(uuid4())},
        {"document_id": "invalid", "workspace_id": str(uuid4())},
        {"document_id": str(uuid4()), "workspace_id": "invalid"},
    ],
)
def test_publisher_rejects_invalid_payload(payload: dict):
    celery_app_mock = Mock()
    publisher = CeleryEventPublisher(app=celery_app_mock)

    with pytest.raises(ValueError):
        publisher.publish(
            event_type="document.process",
            payload=payload,
            event_id=uuid4(),
        )

    celery_app_mock.send_task.assert_not_called()


def test_publisher_rejects_non_mapping_payload():
    celery_app_mock = Mock()
    publisher = CeleryEventPublisher(app=celery_app_mock)

    with pytest.raises(ValueError, match="payload must be a mapping"):
        publisher.publish(
            event_type="document.process",
            payload=None,
            event_id=uuid4(),
        )

    celery_app_mock.send_task.assert_not_called()
