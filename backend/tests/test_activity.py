
"""Integration tests for workspace activity APIs."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent

_UNSET = object()
def register_and_login(
    client,
    *,
    email: str,
) -> tuple[dict, str]:
    """Register a user and return their profile and access token."""

    registration_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert registration_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert login_response.status_code == 200

    return (
        registration_response.json()["user"],
        login_response.json()["access_token"],
    )


def auth_headers(token: str) -> dict[str, str]:
    """Build authorization headers."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client, token: str) -> dict:
    """Create a workspace through the public API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Activity Test Workspace"},
        headers=auth_headers(token),
    )

    assert response.status_code == 201
    return response.json()

def insert_activity_event(
    db_session: Session,
    *,
    workspace_id: str,
    actor_id: str | None,
    event_type: str = "project.created",
    resource_type: str = "project",
    resource_id: str | None | object = _UNSET,
    metadata: dict | None = None,
    created_at: datetime | None = None,
) -> ActivityEvent:
    """Insert a controlled activity event for API testing."""

    event = ActivityEvent(
        workspace_id=workspace_id,
        actor_id=actor_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=(
            uuid4() if resource_id is _UNSET else resource_id
        ),
        event_metadata=metadata or {},
        created_at=created_at or datetime.now(UTC),
    )

    db_session.add(event)
    db_session.flush()

    return event


def test_list_activity_requires_authentication(test_client):
    """Anonymous users must not access workspace activity."""

    response = test_client.get(
        f"/api/v1/workspaces/{uuid4()}/activity",
    )

    assert response.status_code == 401


def test_workspace_member_can_list_activity(
    test_client,
    db_session: Session,
):
    """Workspace members can retrieve their workspace activity."""

    user, token = register_and_login(
        test_client,
        email="activity-owner@example.com",
    )
    workspace = create_workspace(test_client, token)

    event = insert_activity_event(
        db_session,
        workspace_id=workspace["id"],
        actor_id=user["id"],
        metadata={"changed_fields": ["name"]},
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/activity",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["id"] == str(event.id)
    assert item["event_type"] == "project.created"
    assert item["resource_type"] == "project"
    assert item["resource_id"] == str(event.resource_id)
    assert item["actor_id"] == user["id"]
    assert item["metadata"] == {"changed_fields": ["name"]}
    assert item["created_at"] is not None


def test_non_member_cannot_access_workspace_activity(
    test_client,
):
    """Non-members must receive the workspace-not-found response."""

    _, owner_token = register_and_login(
        test_client,
        email="activity-private-owner@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    _, outsider_token = register_and_login(
        test_client,
        email="activity-outsider@example.com",
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/activity",
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Workspace not found."


def test_activity_is_isolated_between_workspaces(
    test_client,
    db_session: Session,
):
    """Activity from another workspace must never be exposed."""

    first_user, first_token = register_and_login(
        test_client,
        email="activity-first@example.com",
    )
    second_user, second_token = register_and_login(
        test_client,
        email="activity-second@example.com",
    )

    first_workspace = create_workspace(test_client, first_token)
    second_workspace = create_workspace(test_client, second_token)

    first_event = insert_activity_event(
        db_session,
        workspace_id=first_workspace["id"],
        actor_id=first_user["id"],
        metadata={"source": "first"},
    )

    insert_activity_event(
        db_session,
        workspace_id=second_workspace["id"],
        actor_id=second_user["id"],
        metadata={"source": "second"},
    )

    response = test_client.get(
        f"/api/v1/workspaces/{first_workspace['id']}/activity",
        headers=auth_headers(first_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["id"] == str(first_event.id)
    assert data["items"][0]["metadata"] == {"source": "first"}


def test_activity_supports_pagination_and_newest_first_ordering(
    test_client,
    db_session: Session,
):
    """Activity pagination must return newest events first."""

    user, token = register_and_login(
        test_client,
        email="activity-pagination@example.com",
    )
    workspace = create_workspace(test_client, token)

    base_time = datetime(2026, 1, 1, tzinfo=UTC)

    oldest_event = insert_activity_event(
        db_session,
        workspace_id=workspace["id"],
        actor_id=user["id"],
        metadata={"sequence": 1},
        created_at=base_time,
    )

    middle_event = insert_activity_event(
        db_session,
        workspace_id=workspace["id"],
        actor_id=user["id"],
        metadata={"sequence": 2},
        created_at=base_time + timedelta(minutes=1),
    )

    newest_event = insert_activity_event(
        db_session,
        workspace_id=workspace["id"],
        actor_id=user["id"],
        metadata={"sequence": 3},
        created_at=base_time + timedelta(minutes=2),
    )

    url = f"/api/v1/workspaces/{workspace['id']}/activity"

    first_response = test_client.get(
        url,
        params={"limit": 2, "offset": 0},
        headers=auth_headers(token),
    )

    assert first_response.status_code == 200

    first_data = first_response.json()

    assert first_data["total"] == 3
    assert [item["id"] for item in first_data["items"]] == [
        str(newest_event.id),
        str(middle_event.id),
    ]

    second_response = test_client.get(
        url,
        params={"limit": 2, "offset": 2},
        headers=auth_headers(token),
    )

    assert second_response.status_code == 200

    second_data = second_response.json()

    assert second_data["total"] == 3
    assert [item["id"] for item in second_data["items"]] == [
        str(oldest_event.id),
    ]


def test_activity_returns_empty_result_for_workspace_without_events(
    test_client,
):
    """Workspaces without events must return an empty collection."""

    _, token = register_and_login(
        test_client,
        email="activity-empty@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/activity",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 0,
    }


def test_activity_supports_nullable_actor_and_resource(
    test_client,
    db_session: Session,
):
    """Deleted actors and resources must serialize as null."""

    _, token = register_and_login(
        test_client,
        email="activity-nullable@example.com",
    )
    workspace = create_workspace(test_client, token)

    event = insert_activity_event(
        db_session,
        workspace_id=workspace["id"],
        actor_id=None,
        resource_id=None,
        metadata={},
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/activity",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    item = response.json()["items"][0]

    assert item["id"] == str(event.id)
    assert item["actor_id"] is None
    assert item["resource_id"] is None
    assert item["metadata"] == {}


@pytest.mark.parametrize(
    ("params", "expected_status"),
    [
        ({"limit": 0}, 422),
        ({"limit": 101}, 422),
        ({"offset": -1}, 422),
    ],
)
def test_activity_rejects_invalid_pagination(
    test_client,
    params: dict,
    expected_status: int,
):
    """Invalid pagination parameters must be rejected."""

    _, token = register_and_login(
        test_client,
        email=f"activity-validation-{uuid4()}@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/activity",
        params=params,
        headers=auth_headers(token),
    )

    assert response.status_code == expected_status
