from fastapi.testclient import TestClient

from app.main import app


def test_database_health_endpoint() -> None:
    """Verify that the API can communicate with PostgreSQL."""

    with TestClient(app) as client:
        response = client.get("/api/v1/health/database")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }
