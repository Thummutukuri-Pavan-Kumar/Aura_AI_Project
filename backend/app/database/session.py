
from collections.abc import Generator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, configure_mappers, sessionmaker

from app.database.engine import create_database_engine

SessionLocal: sessionmaker[Session] | None = None
_engine: Engine | None = None


def initialize_database() -> None:
    """Initialize ORM models, the database engine, and session factory."""

    global SessionLocal, _engine

    if SessionLocal is not None:
        return

    # Register every ORM model before SQLAlchemy configures relationships.
    # This is especially important in Celery workers, which do not import
    # the FastAPI application module.
    import app.database.models  # noqa: F401

    # Fail during initialization if any ORM relationship is unresolved.
    configure_mappers()

    _engine = create_database_engine()

    SessionLocal = sessionmaker(
        bind=_engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


def dispose_database() -> None:
    """Dispose of the database engine and connection pool."""

    global SessionLocal, _engine

    if _engine is not None:
        _engine.dispose()
        _engine = None

    SessionLocal = None


def get_db() -> Generator[Session]:
    """Provide a database session and ensure it is closed."""

    if SessionLocal is None:
        raise RuntimeError("Database has not been initialized.")

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
