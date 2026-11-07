from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.core.config import settings


def create_database_engine() -> Engine:
    """Create the SQLAlchemy database engine."""

    if not settings.database_url:
        raise ValueError("DATABASE_URL is not configured.")

    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800,
    )


engine = create_database_engine()
