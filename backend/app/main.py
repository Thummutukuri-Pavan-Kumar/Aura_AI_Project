
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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
from app.database.session import dispose_database, initialize_database
from app.embeddings.factory import create_embedding_provider
from app.llm.factory import create_llm_provider
from app.modules.activity.router import router as activity_router
from app.modules.auth.router import router as auth_router
from app.modules.conversations.router import router as conversations_router
from app.modules.documents.router import router as documents_router
from app.modules.metadata.router import router as metadata_router
from app.modules.projects.router import router as projects_router
from app.modules.tasks.router import router as tasks_router
from app.modules.tasks.workspace_router import (
    workspace_tasks_router,
)
from app.modules.workspaces.router import router as workspaces_router

configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


def _get_provider_api_key(provider_name: str) -> str:
    """Return the configured API key for a supported provider."""

    provider_keys = {
        "openai": settings.openai_api_key,
        "gemini": settings.gemini_api_key,
    }

    return provider_keys.get(provider_name.strip().lower(), "")


def _get_llm_model(provider_name: str) -> str:
    """Return the configured model name for an LLM provider."""

    models = {
        "openai": settings.openai_model,
        "gemini": settings.gemini_llm_model,
    }

    return models.get(provider_name.strip().lower(), "unknown")


def _get_embedding_model(provider_name: str) -> str:
    """Return the configured model name for an embedding provider."""

    models = {
        "openai": settings.embedding_model,
        "gemini": settings.gemini_embedding_model,
    }

    return models.get(provider_name.strip().lower(), "unknown")


def create_app(*, initialize_db: bool = True) -> FastAPI:
    """Create and configure the AURA AI FastAPI application."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        """Manage independent database, LLM and embedding lifecycles."""

        logger.info("Starting %s", settings.app_name)

        application.state.llm_provider = None
        application.state.embedding_provider = None

        try:
            if initialize_db:
                initialize_database()

            # Initialize the configured LLM independently.
            llm_name = settings.llm_provider.strip().lower()
            llm_api_key = _get_provider_api_key(llm_name)

            if llm_api_key:
                try:
                    application.state.llm_provider = (
                        create_llm_provider(config=settings)
                    )

                    logger.info(
                        "LLM provider initialized: provider=%s model=%s",
                        llm_name,
                        _get_llm_model(llm_name),
                    )

                except Exception:
                    logger.exception(
                        "LLM provider initialization failed: provider=%s. "
                        "AI chat will be unavailable.",
                        llm_name,
                    )
            else:
                logger.warning(
                    "LLM provider API key is not configured: provider=%s. "
                    "AI chat will be unavailable.",
                    llm_name,
                )

            # Initialize the embedding provider independently.
            embedding_name = (
                settings.embedding_provider.strip().lower()
            )
            embedding_api_key = _get_provider_api_key(
                embedding_name
            )

            if embedding_api_key:
                try:
                    application.state.embedding_provider = (
                        create_embedding_provider(config=settings)
                    )

                    logger.info(
                        "Embedding provider initialized: "
                        "provider=%s model=%s",
                        embedding_name,
                        _get_embedding_model(embedding_name),
                    )

                except Exception:
                    logger.exception(
                        "Embedding provider initialization failed: "
                        "provider=%s. Document retrieval will be "
                        "unavailable.",
                        embedding_name,
                    )
            else:
                logger.warning(
                    "Embedding provider API key is not configured: "
                    "provider=%s. Document retrieval will be unavailable.",
                    embedding_name,
                )

            yield

        finally:
            embedding_provider = application.state.embedding_provider

            if embedding_provider is not None:
                try:
                    await embedding_provider.close()
                except Exception:
                    logger.exception(
                        "Failed to close the embedding provider."
                    )
                finally:
                    application.state.embedding_provider = None

            llm_provider = application.state.llm_provider

            if llm_provider is not None:
                try:
                    await llm_provider.close()
                except Exception:
                    logger.exception(
                        "Failed to close the LLM provider."
                    )
                finally:
                    application.state.llm_provider = None

            if initialize_db:
                dispose_database()

            logger.info("Shutting down %s", settings.app_name)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Secure Autonomous Intelligence Platform",
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS",
        ],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
        ],
    )

    application.add_exception_handler(
        IntegrityError,
        integrity_error_handler,
    )

    application.add_exception_handler(
        OperationalError,
        operational_error_handler,
    )

    application.add_exception_handler(
        SQLAlchemyError,
        database_error_handler,
    )

    application.include_router(
        health_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        database_health_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        auth_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        metadata_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        workspaces_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        projects_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        tasks_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        activity_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        workspace_tasks_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        conversations_router,
        prefix=settings.api_v1_prefix,
    )

    application.include_router(
        documents_router,
        prefix=settings.api_v1_prefix,
    )

    @application.get("/", tags=["Root"])
    async def root() -> dict[str, str]:
        """Return basic application information."""

        return {
            "application": settings.app_name,
            "message": "AURA AI API is running.",
            "docs": "/docs",
        }

    return application


app = create_app()
