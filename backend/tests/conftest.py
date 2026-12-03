from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.database import models  # noqa: F401
from app.database.session import get_db
from app.embeddings.dependencies import get_embedding_provider
from app.embeddings.schemas import EmbeddingResponse
from app.main import create_app


class TestEmbeddingProvider:
    """Deterministic embedding provider for API integration tests."""

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        dimensions = settings.embedding_dimensions

        return EmbeddingResponse(
            embeddings=tuple(
                tuple([1.0] + [0.0] * (dimensions - 1))
                for _ in texts
            ),
            model=settings.embedding_model,
            dimensions=dimensions,
            total_tokens=5 * len(texts),
        )

    async def close(self) -> None:
        """No external resources need to be closed."""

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


@pytest.fixture()
def test_client(db_session: Session) -> Generator[TestClient]:
    """Provide a test client using the isolated test database session."""

    test_app = create_app(initialize_db=False)

    def override_get_db() -> Generator[Session]:
        yield db_session

    test_app.dependency_overrides[get_db] = override_get_db
    test_app.dependency_overrides[get_embedding_provider] = (
        lambda: TestEmbeddingProvider()
    )

    try:
        with TestClient(test_app) as client:
            yield client
    finally:
        test_app.dependency_overrides.pop(get_db, None)
