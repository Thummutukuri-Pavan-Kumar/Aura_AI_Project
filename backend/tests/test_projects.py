from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent
from app.modules.projects.models import Project
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


def register_and_login(client, *, email: str) -> tuple[dict, str]:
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
    """Build an authorization header."""
    return {"Authorization": f"Bearer {token}"}


def create_workspace(client, token: str) -> dict:
    """Create a workspace through the API."""
    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Project Test Workspace"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


def add_workspace_member(
    db_session: Session,
    *,
    workspace_id: str,
    user_id: str,
    role: str = "member",
) -> None:
    """Add an existing user to a workspace for authorization tests."""
    user = db_session.get(User, user_id)
    assert user is not None

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace_id,
            user_id=user.id,
            role=role,
        )
    )
    db_session.commit()


def create_project(
    client, token: str, workspace_id: str, name: str = "AURA Project"
) -> dict:
    """Create a project through the API."""
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/projects",
        json={
            "name": name,
            "description": "Integration test project",
        },
        headers=auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


# ---------------------------------------------------------------------------
# Project creation
# ---------------------------------------------------------------------------


def test_owner_can_create_project(test_client):
    _, token = register_and_login(
        test_client,
        email="project-owner@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "AURA Platform", "description": "AI workspace"},
        headers=auth_headers(token),
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "AURA Platform"
    assert data["description"] == "AI workspace"
    assert data["workspace_id"] == workspace["id"]
    assert data["is_archived"] is False


def test_project_creation_requires_authentication(test_client):
    response = test_client.post(
        f"/api/v1/workspaces/{uuid4()}/projects",
        json={"name": "Unauthorized"},
    )
    assert response.status_code == 401


def test_regular_member_cannot_create_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="create-project-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="create-project-member@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "Forbidden Project"},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_admin_can_create_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="admin-create-owner@example.com",
    )
    admin, admin_token = register_and_login(
        test_client,
        email="admin-create-user@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=admin["id"],
        role="admin",
    )

    project = create_project(
        test_client,
        admin_token,
        workspace["id"],
    )

    assert project["created_by"] == admin["id"]


def test_non_member_cannot_create_project(test_client):
    _, owner_token = register_and_login(
        test_client,
        email="nonmember-create-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="nonmember-create-outsider@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "Outsider Project"},
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_create_project_rejects_blank_name(test_client):
    _, token = register_and_login(
        test_client,
        email="blank-project-name@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "   "},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_create_project_rejects_null_name(test_client):
    _, token = register_and_login(
        test_client,
        email="null-project-name@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": None},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_create_project_rejects_duplicate_name(test_client):
    _, token = register_and_login(
        test_client,
        email="duplicate-project@example.com",
    )
    workspace = create_workspace(test_client, token)

    create_project(test_client, token, workspace["id"], "Duplicate")

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "Duplicate"},
        headers=auth_headers(token),
    )

    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Project listing and retrieval
# ---------------------------------------------------------------------------


def test_workspace_member_can_list_projects(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="list-project-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="list-project-member@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    create_project(test_client, owner_token, workspace["id"], "Project One")
    create_project(test_client, owner_token, workspace["id"], "Project Two")

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["items"]) == 2


def test_project_listing_supports_pagination(test_client):
    _, token = register_and_login(
        test_client,
        email="project-pagination@example.com",
    )
    workspace = create_workspace(test_client, token)

    for index in range(3):
        create_project(
            test_client,
            token,
            workspace["id"],
            f"Pagination Project {index}",
        )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects?limit=1&offset=1",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["total"] == 3


@pytest.mark.parametrize(
    "query",
    [
        "?limit=0",
        "?limit=101",
        "?offset=-1",
    ],
)
def test_project_listing_rejects_invalid_pagination(test_client, query):
    _, token = register_and_login(
        test_client,
        email=f"invalid-project-pagination-{uuid4()}@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects{query}",
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_non_member_cannot_list_projects(test_client):
    _, owner_token = register_and_login(
        test_client,
        email="list-isolation-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="list-isolation-outsider@example.com",
    )
    workspace = create_workspace(test_client, owner_token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_member_can_retrieve_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="retrieve-project-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="retrieve-project-member@example.com",
    )
    workspace = create_workspace(test_client, owner_token)
    project = create_project(test_client, owner_token, workspace["id"])

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == project["id"]


def test_project_retrieval_rejects_unknown_project(test_client):
    _, token = register_and_login(
        test_client,
        email="unknown-project@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{uuid4()}",
        headers=auth_headers(token),
    )

    assert response.status_code == 404


def test_project_retrieval_enforces_workspace_isolation(test_client):
    _, first_token = register_and_login(
        test_client,
        email="project-isolation-first@example.com",
    )
    _, second_token = register_and_login(
        test_client,
        email="project-isolation-second@example.com",
    )
    first_workspace = create_workspace(test_client, first_token)
    second_workspace = create_workspace(test_client, second_token)
    project = create_project(
        test_client,
        first_token,
        first_workspace["id"],
    )

    response = test_client.get(
        f"/api/v1/workspaces/{second_workspace['id']}/projects/{project['id']}",
        headers=auth_headers(second_token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Project updates
# ---------------------------------------------------------------------------


def test_owner_can_update_project(test_client):
    _, token = register_and_login(
        test_client,
        email="update-project-owner@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": "Updated Project"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Project"


def test_admin_can_update_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="update-admin-owner@example.com",
    )
    admin, admin_token = register_and_login(
        test_client,
        email="update-admin-user@example.com",
    )
    workspace = create_workspace(test_client, owner_token)
    project = create_project(test_client, owner_token, workspace["id"])

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=admin["id"],
        role="admin",
    )

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"description": "Updated by admin"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Updated by admin"


def test_regular_member_cannot_update_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="update-member-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="update-member-user@example.com",
    )
    workspace = create_workspace(test_client, owner_token)
    project = create_project(test_client, owner_token, workspace["id"])

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": "Forbidden Update"},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_project_update_rejects_empty_payload(test_client):
    _, token = register_and_login(
        test_client,
        email="empty-project-update@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_project_update_rejects_null_name(test_client):
    _, token = register_and_login(
        test_client,
        email="null-project-update@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": None},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_project_update_rejects_duplicate_name(test_client):
    _, token = register_and_login(
        test_client,
        email="update-duplicate-project@example.com",
    )
    workspace = create_workspace(test_client, token)
    create_project(test_client, token, workspace["id"], "Existing")
    project = create_project(test_client, token, workspace["id"], "Target")

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": "Existing"},
        headers=auth_headers(token),
    )

    assert response.status_code == 409


def test_project_update_rejects_archived_project(test_client):
    _, token = register_and_login(
        test_client,
        email="update-archived-project@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    archive_response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(token),
    )
    assert archive_response.status_code == 200

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": "Cannot Update"},
        headers=auth_headers(token),
    )

    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Project archiving
# ---------------------------------------------------------------------------


def test_owner_can_archive_project(test_client, db_session):
    _, token = register_and_login(
        test_client,
        email="archive-project-owner@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True

    stored_project = db_session.get(Project, project["id"])
    assert stored_project is not None
    assert stored_project.is_archived is True


def test_admin_can_archive_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="archive-admin-owner@example.com",
    )
    admin, admin_token = register_and_login(
        test_client,
        email="archive-admin-user@example.com",
    )
    workspace = create_workspace(test_client, owner_token)
    project = create_project(test_client, owner_token, workspace["id"])

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=admin["id"],
        role="admin",
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True


def test_regular_member_cannot_archive_project(test_client, db_session):
    _, owner_token = register_and_login(
        test_client,
        email="archive-member-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="archive-member-user@example.com",
    )
    workspace = create_workspace(test_client, owner_token)
    project = create_project(test_client, owner_token, workspace["id"])

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_archived_project_is_hidden_by_default(test_client):
    _, token = register_and_login(
        test_client,
        email="archived-hidden@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(token),
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_archived_project_can_be_included_explicitly(test_client):
    _, token = register_and_login(
        test_client,
        email="archived-included@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive",
        headers=auth_headers(token),
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects?include_archived=true",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["is_archived"] is True


def test_project_creation_rejects_inconsistent_workspace_ownership(
    test_client,
    db_session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="ownership-owner@example.com",
    )

    admin, admin_token = register_and_login(
        test_client,
        email="ownership-admin@example.com",
    )

    replacement, _ = register_and_login(
        test_client,
        email="ownership-replacement@example.com",
    )

    workspace_data = create_workspace(
        test_client,
        owner_token,
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace_data["id"],
        user_id=admin["id"],
        role="admin",
    )

    workspace = db_session.get(
        Workspace,
        workspace_data["id"],
    )

    assert workspace is not None

    # Simulate corrupted ownership data.
    workspace.owner_id = replacement["id"]
    db_session.commit()

    response = test_client.post(
        f"/api/v1/workspaces/{workspace_data['id']}/projects",
        headers=auth_headers(admin_token),
        json={
            "name": "Unauthorized Project",
            "description": "This project must not be created.",
        },
    )

    assert response.status_code == 403
    assert (
        response.json()["detail"]
        == "Workspace ownership configuration is inconsistent."
    )


# ---------------------------------------------------------------------------
# Project activity events
# ---------------------------------------------------------------------------


def test_project_creation_records_activity_event(test_client, db_session):
    user, token = register_and_login(
        test_client,
        email="activity-project-create@example.com",
    )
    workspace = create_workspace(test_client, token)

    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "project.created",
                ActivityEvent.resource_id == project["id"],
            )
        ).all()
    )

    assert len(events) == 1
    assert str(events[0].actor_id) == user["id"]
    assert events[0].resource_type == "project"
    assert events[0].event_metadata == {}


def test_project_update_records_changed_fields(test_client, db_session):
    user, token = register_and_login(
        test_client,
        email="activity-project-update@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={
            "name": "Activity Updated Project",
            "description": "Updated description",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    event = db_session.scalar(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "project.updated",
            ActivityEvent.resource_id == project["id"],
        )
    )

    assert event is not None
    assert str(event.actor_id) == user["id"]
    assert event.event_metadata == {
        "changed_fields": ["description", "name"],
    }


def test_project_no_op_update_does_not_record_activity(
    test_client,
    db_session,
):
    _, token = register_and_login(
        test_client,
        email="activity-project-noop@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}",
        json={"name": project["name"]},
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    event = db_session.scalar(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "project.updated",
            ActivityEvent.resource_id == project["id"],
        )
    )

    assert event is None


def test_repeated_project_archival_records_one_event(
    test_client,
    db_session,
):
    user, token = register_and_login(
        test_client,
        email="activity-project-archive@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    url = (
        f"/api/v1/workspaces/{workspace['id']}"
        f"/projects/{project['id']}/archive"
    )

    first_response = test_client.post(
        url,
        headers=auth_headers(token),
    )
    second_response = test_client.post(
        url,
        headers=auth_headers(token),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["is_archived"] is True

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "project.archived",
                ActivityEvent.resource_id == project["id"],
            )
        ).all()
    )

    assert len(events) == 1
    assert str(events[0].actor_id) == user["id"]


def test_failed_project_creation_does_not_record_activity(
    test_client,
    db_session,
):
    _, token = register_and_login(
        test_client,
        email="activity-project-failure@example.com",
    )
    workspace = create_workspace(test_client, token)

    create_project(
        test_client,
        token,
        workspace["id"],
        "Existing Activity Project",
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={"name": "Existing Activity Project"},
        headers=auth_headers(token),
    )

    assert response.status_code == 409

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "project.created",
            )
        ).all()
    )

    assert len(events) == 1