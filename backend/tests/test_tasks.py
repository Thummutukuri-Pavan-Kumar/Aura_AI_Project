from uuid import uuid4

from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceMember


def register_and_login(client, *, email: str) -> tuple[dict, str]:
    """Register a user and return their profile and access token."""

    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert login.status_code == 200

    return (
        registration.json()["user"],
        login.json()["access_token"],
    )


def auth_headers(token: str) -> dict[str, str]:
    """Build an authorization header."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client, token: str) -> dict:
    """Create a workspace through the API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Task Test Workspace"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201

    return response.json()


def create_project(
    client,
    token: str,
    workspace_id: str,
    name: str = "Task Test Project",
) -> dict:
    """Create a project through the API."""

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/projects",
        json={
            "name": name,
            "description": "Project for task API tests",
        },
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
    """Add an existing user to a workspace."""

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


def create_task(
    client,
    token: str,
    workspace_id: str,
    project_id: str,
    *,
    title: str = "Implement task API",
    **overrides,
) -> dict:
    """Create a task through the API."""

    payload = {
        "title": title,
        "description": "Task integration test",
        **overrides,
    }

    response = client.post(
        (f"/api/v1/workspaces/{workspace_id}/projects/{project_id}/tasks"),
        json=payload,
        headers=auth_headers(token),
    )

    assert response.status_code == 201, response.text

    return response.json()


def task_url(workspace_id: str, project_id: str) -> str:
    """Build the task collection URL."""

    return f"/api/v1/workspaces/{workspace_id}/projects/{project_id}/tasks"


# ---------------------------------------------------------------------------
# Task creation
# ---------------------------------------------------------------------------


def test_workspace_owner_can_create_task(test_client):
    _, token = register_and_login(
        test_client,
        email="task-owner@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={
            "title": "Implement task creation",
            "description": "Create the task endpoint",
            "priority": "high",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Implement task creation"
    assert data["description"] == "Create the task endpoint"
    assert data["status"] == "todo"
    assert data["priority"] == "high"
    assert data["project_id"] == project["id"]
    assert data["assigned_to"] is None


def test_workspace_member_can_create_task(
    test_client,
    db_session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="task-member-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="task-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    task = create_task(
        test_client,
        member_token,
        workspace["id"],
        project["id"],
    )

    assert task["created_by"] == member["id"]


def test_task_creation_requires_authentication(test_client):
    response = test_client.post(
        task_url(str(uuid4()), str(uuid4())),
        json={"title": "Unauthorized task"},
    )

    assert response.status_code == 401


def test_task_creation_rejects_empty_title(test_client):
    _, token = register_and_login(
        test_client,
        email="task-empty-title@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={"title": "   "},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_task_creation_rejects_invalid_priority(test_client):
    _, token = register_and_login(
        test_client,
        email="task-invalid-priority@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={
            "title": "Invalid priority task",
            "priority": "critical",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Task retrieval and listing
# ---------------------------------------------------------------------------


def test_workspace_member_can_list_tasks(
    test_client,
    db_session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="task-list-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="task-list-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    create_task(
        test_client,
        owner_token,
        workspace["id"],
        project["id"],
        title="Task One",
    )

    create_task(
        test_client,
        owner_token,
        workspace["id"],
        project["id"],
        title="Task Two",
    )

    response = test_client.get(
        task_url(workspace["id"], project["id"]),
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2


def test_task_listing_supports_status_filter(test_client):
    _, token = register_and_login(
        test_client,
        email="task-status-filter@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Todo task",
        status="todo",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Completed task",
        status="completed",
    )

    response = test_client.get(
        f"{task_url(workspace['id'], project['id'])}?status=completed",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["status"] == "completed"


def test_task_listing_supports_pagination(test_client):
    _, token = register_and_login(
        test_client,
        email="task-pagination@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    for number in range(3):
        create_task(
            test_client,
            token,
            workspace["id"],
            project["id"],
            title=f"Pagination task {number}",
        )

    response = test_client.get(
        f"{task_url(workspace['id'], project['id'])}?limit=2&offset=0",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2


def test_workspace_member_can_retrieve_task(test_client):
    _, token = register_and_login(
        test_client,
        email="task-retrieve@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.get(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == task["id"]


def test_task_retrieval_rejects_task_from_another_project(
    test_client,
):
    _, token = register_and_login(
        test_client,
        email="task-project-isolation@example.com",
    )

    workspace = create_workspace(test_client, token)

    first_project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    second_project = create_project(
        test_client,
        token,
        workspace["id"],
        name="Another Task Test Project",
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        first_project["id"],
    )

    response = test_client.get(
        (f"{task_url(workspace['id'], second_project['id'])}/{task['id']}"),
        headers=auth_headers(token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Task updates
# ---------------------------------------------------------------------------


def test_workspace_member_can_update_task(test_client):
    _, token = register_and_login(
        test_client,
        email="task-update@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={
            "title": "Updated task title",
            "status": "in_progress",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated task title"
    assert response.json()["status"] == "in_progress"


def test_task_update_can_clear_description(test_client):
    _, token = register_and_login(
        test_client,
        email="task-clear-description@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={"description": None},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_task_update_rejects_empty_payload(test_client):
    _, token = register_and_login(
        test_client,
        email="task-empty-update@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_task_update_rejects_null_status(test_client):
    _, token = register_and_login(
        test_client,
        email="task-null-status@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={"status": None},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Task assignment
# ---------------------------------------------------------------------------


def test_task_creation_rejects_user_outside_workspace(
    test_client,
):
    owner, owner_token = register_and_login(
        test_client,
        email="task-assignment-owner@example.com",
    )

    outsider, _ = register_and_login(
        test_client,
        email="task-assignment-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)
    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={
            "title": "Invalid assignment",
            "assigned_to": outsider["id"],
        },
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 422
    assert "must belong to this workspace" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Task deletion
# ---------------------------------------------------------------------------


def test_member_can_delete_own_task(test_client, db_session):
    owner, owner_token = register_and_login(
        test_client,
        email="task-delete-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="task-delete-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    task = create_task(
        test_client,
        member_token,
        workspace["id"],
        project["id"],
    )

    response = test_client.delete(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 204


def test_member_cannot_delete_another_users_task(
    test_client,
    db_session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="task-delete-owner-two@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="task-delete-member-two@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    task = create_task(
        test_client,
        owner_token,
        workspace["id"],
        project["id"],
    )

    response = test_client.delete(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_workspace_owner_can_delete_another_users_task(
    test_client,
    db_session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="task-manager-delete-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="task-manager-delete-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    task = create_task(
        test_client,
        member_token,
        workspace["id"],
        project["id"],
    )

    response = test_client.delete(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 204


# ---------------------------------------------------------------------------
# Archived projects and workspace isolation
# ---------------------------------------------------------------------------


def test_task_creation_is_rejected_for_archived_project(test_client):
    _, token = register_and_login(
        test_client,
        email="task-archived-project@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    archive_response = test_client.post(
        (f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/archive"),
        headers=auth_headers(token),
    )

    assert archive_response.status_code == 200

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={"title": "Should not be created"},
        headers=auth_headers(token),
    )

    assert response.status_code == 409


def test_non_member_cannot_access_tasks(test_client):
    owner, owner_token = register_and_login(
        test_client,
        email="task-isolation-owner@example.com",
    )

    outsider, outsider_token = register_and_login(
        test_client,
        email="task-isolation-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    response = test_client.get(
        task_url(workspace["id"], project["id"]),
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404
