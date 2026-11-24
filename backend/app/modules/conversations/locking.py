
import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.engine import Connection, Engine

logger = logging.getLogger(__name__)


class ChatTurnInProgressError(Exception):
    """Raised when another request is generating a response."""


def _get_advisory_lock_key(conversation_id: UUID) -> int:
    """Convert a UUID into a signed PostgreSQL BIGINT lock key.

    PostgreSQL advisory locks accept a signed 64-bit integer. We use
    the lower 64 bits of the conversation UUID. A collision is
    theoretically possible, but extremely unlikely for UUID-based IDs.
    """

    key = conversation_id.int & ((1 << 64) - 1)

    if key >= (1 << 63):
        key -= 1 << 64

    return key


@dataclass
class ConversationTurnLock:
    """Represent an acquired PostgreSQL session-level advisory lock."""

    connection: Connection
    lock_key: int
    owns_connection: bool
    released: bool = False

    def release(self) -> None:
        """Release the advisory lock and close an owned connection."""

        if self.released:
            return

        self.released = True

        try:
            unlocked = self.connection.execute(
                select(func.pg_advisory_unlock(self.lock_key))
            ).scalar_one()

            if self.owns_connection:
                self.connection.commit()

            if not unlocked:
                logger.warning(
                    "Conversation advisory lock was not held during release: "
                    "lock_key=%s",
                    self.lock_key,
                )

        except Exception:
            logger.exception(
                "Failed to release conversation advisory lock: lock_key=%s",
                self.lock_key,
            )

            if self.owns_connection:
                self.connection.invalidate()

        finally:
            if self.owns_connection:
                self.connection.close()

    def __enter__(self) -> "ConversationTurnLock":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object | None,
    ) -> None:
        self.release()


def acquire_conversation_turn_lock(
    bind: Engine | Connection,
    conversation_id: UUID,
) -> ConversationTurnLock:
    """Acquire a non-blocking lock for one conversation.

    Normal application sessions receive an Engine, so this function
    opens and retains a dedicated connection for the duration of the
    chat turn.

    Transaction-isolated tests may provide an existing Connection.
    In that case, the caller retains ownership of the connection.
    """

    owns_connection = isinstance(bind, Engine)

    if owns_connection:
        connection = bind.connect()
    elif isinstance(bind, Connection):
        connection = bind
    else:
        raise TypeError(
            "Expected a SQLAlchemy Engine or Connection."
        )

    lock_key = _get_advisory_lock_key(conversation_id)

    try:
        acquired = connection.execute(
            select(func.pg_try_advisory_lock(lock_key))
        ).scalar_one()

        # End the implicit transaction on a dedicated connection.
        # PostgreSQL session-level advisory locks survive COMMIT.
        if owns_connection:
            connection.commit()

        if not acquired:
            raise ChatTurnInProgressError(
                "Another request is already processing this conversation."
            )

        logger.debug(
            "Conversation turn lock acquired: conversation_id=%s",
            conversation_id,
        )

        return ConversationTurnLock(
            connection=connection,
            lock_key=lock_key,
            owns_connection=owns_connection,
        )

    except Exception:
        if owns_connection:
            connection.rollback()
            connection.close()

        raise
