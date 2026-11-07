import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from app.api.v1.database_health import router as database_health_router
from app.api.v1.health import router as health_router
from app.core.config import settings
from app.core.exceptions import (
    database_error_handler,
    integrity_error_handler,
    operational_error_handler,
)
from app.core.logging import configure_logging

configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Manage application lifecycle."""

    logger.info("Starting %s", settings.app_name)

    yield

    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Secure Autonomous Intelligence Platform",
    debug=settings.debug,
    lifespan=lifespan,
)
app.add_exception_handler(
    IntegrityError,
    integrity_error_handler,
)

app.add_exception_handler(
    OperationalError,
    operational_error_handler,
)

app.add_exception_handler(
    SQLAlchemyError,
    database_error_handler,
)
app.include_router(
    health_router,
    prefix=settings.api_v1_prefix,
)
app.include_router(
    database_health_router,
    prefix=settings.api_v1_prefix,
)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    """Return basic application information."""

    return {
        "application": settings.app_name,
        "message": "AURA AI API is running.",
        "docs": "/docs",
    }
