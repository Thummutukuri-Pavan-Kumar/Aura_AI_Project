from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


@pytest.fixture()
def cors_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient]:
    """Create an isolated client for CORS middleware tests."""

    monkeypatch.setattr(
        settings,
        "cors_allowed_origins",
        ["http://frontend.test"],
    )

    application = create_app(initialize_db=False)

    with TestClient(application) as client:
        yield client


def test_cors_allows_configured_origin(
    cors_client: TestClient,
) -> None:
    """Configured frontend origins should pass CORS preflight."""

    response = cors_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://frontend.test",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type"
            ),
        },
    )

    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://frontend.test"
    )
    assert (
        response.headers["access-control-allow-credentials"]
        == "true"
    )
    assert "POST" in response.headers["access-control-allow-methods"]


def test_cors_rejects_unconfigured_origin(
    cors_client: TestClient,
) -> None:
    """Unconfigured origins must not receive CORS permission."""

    response = cors_client.get(
        "/",
        headers={
            "Origin": "http://untrusted.example",
        },
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers