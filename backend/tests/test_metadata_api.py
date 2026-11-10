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


def test_list_metadata_endpoint_returns_records(test_client):
    """Verify that the metadata list endpoint returns created records."""

    test_client.post(
        "/api/v1/metadata",
        json={"key": "project_name", "value": "AURA AI"},
    )
    test_client.post(
        "/api/v1/metadata",
        json={"key": "project_version", "value": "0.1.0"},
    )

    response = test_client.get("/api/v1/metadata")

    assert response.status_code == 200

    data = response.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    assert data["limit"] == 20
    assert data["offset"] == 0


def test_list_metadata_endpoint_supports_pagination(test_client):
    """Verify limit and offset pagination."""

    for index in range(3):
        test_client.post(
            "/api/v1/metadata",
            json={
                "key": f"pagination_key_{index}",
                "value": f"value_{index}",
            },
        )

    response = test_client.get(
        "/api/v1/metadata",
        params={"limit": 2, "offset": 1},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 1


def test_get_metadata_endpoint_returns_record(test_client):
    """Verify retrieval of an existing metadata record."""

    create_response = test_client.post(
        "/api/v1/metadata",
        json={"key": "environment", "value": "development"},
    )

    metadata_id = create_response.json()["id"]

    response = test_client.get(f"/api/v1/metadata/{metadata_id}")

    assert response.status_code == 200
    assert response.json()["id"] == metadata_id
    assert response.json()["key"] == "environment"
    assert response.json()["value"] == "development"


def test_get_metadata_endpoint_returns_404_for_missing_record(test_client):
    """Verify that a missing metadata record returns HTTP 404."""

    response = test_client.get("/api/v1/metadata/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Metadata not found."


def test_update_metadata_endpoint(test_client):
    """Verify that an existing metadata record can be updated."""

    create_response = test_client.post(
        "/api/v1/metadata",
        json={"key": "environment", "value": "development"},
    )
    metadata_id = create_response.json()["id"]

    response = test_client.patch(
        f"/api/v1/metadata/{metadata_id}",
        json={"value": "production"},
    )

    assert response.status_code == 200
    assert response.json()["key"] == "environment"
    assert response.json()["value"] == "production"


def test_update_metadata_endpoint_returns_404(test_client):
    """Verify updating a missing record returns 404."""

    response = test_client.patch(
        "/api/v1/metadata/999999",
        json={"value": "production"},
    )

    assert response.status_code == 404


def test_update_metadata_endpoint_rejects_empty_payload(test_client):
    """Verify an empty update payload is rejected."""

    create_response = test_client.post(
        "/api/v1/metadata",
        json={"key": "environment", "value": "development"},
    )
    metadata_id = create_response.json()["id"]

    response = test_client.patch(
        f"/api/v1/metadata/{metadata_id}",
        json={},
    )

    assert response.status_code == 422


def test_update_metadata_endpoint_rejects_duplicate_key(test_client):
    """Verify updating to an existing key returns a conflict."""

    test_client.post(
        "/api/v1/metadata",
        json={"key": "first_key", "value": "first"},
    )
    second_response = test_client.post(
        "/api/v1/metadata",
        json={"key": "second_key", "value": "second"},
    )
    metadata_id = second_response.json()["id"]

    response = test_client.patch(
        f"/api/v1/metadata/{metadata_id}",
        json={"key": "first_key"},
    )

    assert response.status_code == 409


def test_delete_metadata_endpoint(test_client):
    """Verify that an existing metadata record can be deleted."""

    create_response = test_client.post(
        "/api/v1/metadata",
        json={"key": "temporary", "value": "delete me"},
    )
    metadata_id = create_response.json()["id"]

    response = test_client.delete(f"/api/v1/metadata/{metadata_id}")

    assert response.status_code == 204

    get_response = test_client.get(f"/api/v1/metadata/{metadata_id}")
    assert get_response.status_code == 404


def test_delete_metadata_endpoint_returns_404(test_client):
    """Verify deleting a missing record returns 404."""

    response = test_client.delete("/api/v1/metadata/999999")

    assert response.status_code == 404
