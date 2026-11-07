from fastapi.testclient import TestClient


def test_database_health_endpoint(test_client: TestClient) -> None:
    """Verify that the API can communicate with PostgreSQL."""

    response = test_client.get("/api/v1/health/database")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }
