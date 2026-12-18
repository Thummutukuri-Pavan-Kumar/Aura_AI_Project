from unittest.mock import Mock

from celery.signals import worker_process_shutdown, worker_shutdown

from app.workers import tasks as worker_tasks


def test_worker_process_shutdown_disposes_database(monkeypatch):
    dispose_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.database_session,
        "dispose_database",
        dispose_mock,
    )

    worker_process_shutdown.send(sender="test-worker-process")

    dispose_mock.assert_called_once_with()


def test_worker_shutdown_disposes_database(monkeypatch):
    dispose_mock = Mock()

    monkeypatch.setattr(
        worker_tasks.database_session,
        "dispose_database",
        dispose_mock,
    )

    worker_shutdown.send(sender="test-worker")

    dispose_mock.assert_called_once_with()
