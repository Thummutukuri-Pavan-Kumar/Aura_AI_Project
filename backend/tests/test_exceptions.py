from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from app.core.exceptions import (
    database_error_handler,
    integrity_error_handler,
    operational_error_handler,
)


def create_exception_test_app() -> FastAPI:
    """Create an isolated FastAPI application for exception handler tests."""

    test_app = FastAPI()

    test_app.add_exception_handler(
        IntegrityError,
        integrity_error_handler,
    )
    test_app.add_exception_handler(
        OperationalError,
        operational_error_handler,
    )
    test_app.add_exception_handler(
        SQLAlchemyError,
        database_error_handler,
    )

    @test_app.get("/test-integrity-error")
    def raise_integrity_error() -> None:
        raise IntegrityError(
            "INSERT INTO app_metadata",
            {},
            Exception("Duplicate key violation"),
        )

    @test_app.get("/test-operational-error")
    def raise_operational_error() -> None:
        raise OperationalError(
            "SELECT 1",
            {},
            Exception("Database connection failed"),
        )

    @test_app.get("/test-database-error")
    def raise_database_error() -> None:
        raise SQLAlchemyError("Internal database failure")

    return test_app


def test_integrity_error_returns_409() -> None:
    """Verify that integrity violations return HTTP 409."""

    client = TestClient(
        create_exception_test_app(),
        raise_server_exceptions=False,
    )

    response = client.get("/test-integrity-error")

    assert response.status_code == 409
    assert response.json() == {
        "error": "conflict",
        "message": "The requested operation conflicts with existing data.",
    }


def test_operational_error_returns_503() -> None:
    """Verify that operational errors return HTTP 503."""

    client = TestClient(
        create_exception_test_app(),
        raise_server_exceptions=False,
    )

    response = client.get("/test-operational-error")

    assert response.status_code == 503
    assert response.json() == {
        "error": "service_unavailable",
        "message": "The database service is temporarily unavailable.",
    }


def test_database_error_returns_500() -> None:
    """Verify that unexpected database errors return HTTP 500."""

    client = TestClient(
        create_exception_test_app(),
        raise_server_exceptions=False,
    )

    response = client.get("/test-database-error")

    assert response.status_code == 500
    assert response.json() == {
        "error": "database_error",
        "message": "An internal database error occurred.",
    }


def test_database_errors_do_not_expose_internal_details() -> None:
    """Verify that internal database details are not exposed."""

    client = TestClient(
        create_exception_test_app(),
        raise_server_exceptions=False,
    )

    response = client.get("/test-operational-error")

    assert "Database connection failed" not in response.text
    assert "SELECT 1" not in response.text
