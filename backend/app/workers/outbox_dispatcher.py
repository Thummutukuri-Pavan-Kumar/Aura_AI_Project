
"""Standalone process for dispatching transactional outbox events."""

import argparse
import logging
import signal
import threading

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.database import session as database_session
from app.modules.outbox.dispatcher import dispatch_pending_events
from app.workers.publishers import CeleryEventPublisher

logger = logging.getLogger(__name__)


def positive_float(value: str) -> float:
    """Validate a positive floating-point CLI argument."""

    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Value must be a valid number."
        ) from exc

    if parsed <= 0:
        raise argparse.ArgumentTypeError(
            "Value must be greater than zero."
        )

    return parsed


def positive_int(value: str) -> int:
    """Validate a positive integer CLI argument."""

    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Value must be a valid integer."
        ) from exc

    if parsed <= 0:
        raise argparse.ArgumentTypeError(
            "Value must be greater than zero."
        )

    return parsed


def parse_arguments() -> argparse.Namespace:
    """Parse dispatcher runtime configuration."""

    parser = argparse.ArgumentParser(
        description="AURA AI transactional outbox dispatcher."
    )

    parser.add_argument(
        "--poll-interval",
        type=positive_float,
        default=2.0,
        help="Seconds between polling attempts (default: 2).",
    )

    parser.add_argument(
        "--batch-size",
        type=positive_int,
        default=100,
        help="Maximum events processed per polling attempt (default: 100).",
    )

    return parser.parse_args()


def run_dispatcher(
    *,
    poll_interval: float = 2.0,
    batch_size: int = 100,
    stop_event: threading.Event | None = None,
) -> None:
    """Continuously dispatch pending outbox events."""

    if poll_interval <= 0:
        raise ValueError("poll_interval must be greater than zero.")

    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero.")

    shutdown_event = stop_event or threading.Event()
    publisher = CeleryEventPublisher()

    database_session.initialize_database()

    session_factory = database_session.SessionLocal

    if session_factory is None:
        database_session.dispose_database()
        raise RuntimeError(
            "Database session factory initialization failed."
        )

    logger.info(
        "AURA outbox dispatcher started. "
        "poll_interval=%s batch_size=%s",
        poll_interval,
        batch_size,
    )

    try:
        while not shutdown_event.is_set():
            try:
                with session_factory() as db:
                    result = dispatch_pending_events(
                        db,
                        publisher,
                        batch_size=batch_size,
                    )

                if result.claimed:
                    logger.info(
                        "Outbox dispatch completed: "
                        "claimed=%s published=%s failed=%s",
                        result.claimed,
                        result.published,
                        result.failed,
                    )
                else:
                    logger.debug(
                        "No pending outbox events found."
                    )

            except Exception:
                logger.exception(
                    "Outbox dispatch cycle failed. "
                    "The dispatcher will retry on its next cycle."
                )

            shutdown_event.wait(poll_interval)

    finally:
        logger.info("Stopping AURA outbox dispatcher.")

        database_session.dispose_database()

        logger.info("Database connections disposed.")


def main() -> None:
    """Configure and start the standalone dispatcher."""

    settings = get_settings()
    configure_logging(settings.log_level)

    arguments = parse_arguments()
    shutdown_event = threading.Event()

    def request_shutdown(
        signum: int,
        frame: object,
    ) -> None:
        logger.info(
            "Shutdown signal received: %s",
            signum,
        )
        shutdown_event.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    run_dispatcher(
        poll_interval=arguments.poll_interval,
        batch_size=arguments.batch_size,
        stop_event=shutdown_event,
    )


if __name__ == "__main__":
    main()
