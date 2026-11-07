from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.database import models  # noqa: F401


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine]:
    """Create an engine for the dedicated test database."""

    test_database_url = settings.test_database_url

    if not test_database_url:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    if "aura_ai_test" not in test_database_url:
        raise RuntimeError("Tests must use the dedicated aura_ai_test database.")

    engine = create_engine(
        test_database_url,
        pool_pre_ping=True,
    )

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(test_engine: Engine) -> Generator[Session]:
    """Provide a transaction-isolated database session."""

    connection = test_engine.connect()
    outer_transaction = connection.begin()

    session_factory = sessionmaker(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    session = session_factory()

    try:
        yield session
    finally:
        session.close()
        outer_transaction.rollback()
        connection.close()
