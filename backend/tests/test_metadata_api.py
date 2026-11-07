from fastapi.testclient import TestClient


def test_create_metadata_endpoint(
    test_client: TestClient,
) -> None:
    """Verify metadata can be created through the API."""

    response = test_client.post(
        "/api/v1/metadata",
        json={
            "key": "api_test_key",
            "value": "Created through API",
        },
    )

    assert response.status_code == 201

    response_data = response.json()

    assert response_data["id"] is not None
    assert response_data["key"] == "api_test_key"
    assert response_data["value"] == "Created through API"


def test_create_metadata_rejects_empty_key(
    test_client: TestClient,
) -> None:
    """Verify an empty metadata key is rejected."""

    response = test_client.post(
        "/api/v1/metadata",
        json={
            "key": "",
            "value": "Test value",
        },
    )

    assert response.status_code == 422


def test_create_metadata_returns_conflict_for_duplicate_key(
    test_client: TestClient,
) -> None:
    """Verify duplicate metadata keys return HTTP 409."""

    payload = {
        "key": "duplicate_api_key",
        "value": "Original value",
    }

    first_response = test_client.post(
        "/api/v1/metadata",
        json=payload,
    )

    assert first_response.status_code == 201

    second_response = test_client.post(
        "/api/v1/metadata",
        json={
            "key": "duplicate_api_key",
            "value": "Duplicate value",
        },
    )

    assert second_response.status_code == 409

    response_text = second_response.text.lower()

    assert "integrityerror" not in response_text
    assert "sqlalchemy" not in response_text
    assert "postgresql" not in response_text
