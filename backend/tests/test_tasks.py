from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.activity.models import ActivityEvent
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

# ---------------------------------------------------------------------------
# Workspace-wide task listing
# ---------------------------------------------------------------------------


def workspace_tasks_url(workspace_id: str) -> str:
    """Build the workspace-wide task collection URL."""

    return f"/api/v1/workspaces/{workspace_id}/tasks"


def test_workspace_member_can_list_tasks_across_projects(test_client):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-list@example.com",
    )

    workspace = create_workspace(test_client, token)

    first_project = create_project(
        test_client,
        token,
        workspace["id"],
        name="First Workspace Project",
    )

    second_project = create_project(
        test_client,
        token,
        workspace["id"],
        name="Second Workspace Project",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        first_project["id"],
        title="Backend API implementation",
        status="in_progress",
        priority="high",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        second_project["id"],
        title="Frontend dashboard implementation",
        status="todo",
        priority="medium",
    )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2

    project_ids = {
        task["project_id"]
        for task in data["items"]
    }

    assert project_ids == {
        first_project["id"],
        second_project["id"],
    }


def test_workspace_task_listing_supports_multiple_filters(test_client):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-filters@example.com",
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
        title="Implement backend search",
        status="in_progress",
        priority="high",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Implement frontend search",
        status="todo",
        priority="high",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Write backend documentation",
        status="in_progress",
        priority="low",
    )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={
            "search": "backend",
            "status": "in_progress",
            "priority": "high",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["title"] == "Implement backend search"


def test_workspace_task_listing_supports_pagination(test_client):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-pagination@example.com",
    )

    workspace = create_workspace(test_client, token)

    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    for number in range(5):
        create_task(
            test_client,
            token,
            workspace["id"],
            project["id"],
            title=f"Workspace pagination task {number}",
        )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={
            "limit": 2,
            "offset": 1,
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 5
    assert len(data["items"]) == 2


def test_workspace_task_listing_supports_overdue_filter(test_client):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-overdue@example.com",
    )

    workspace = create_workspace(test_client, token)

    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    now = datetime.now(UTC)

    overdue_open_task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Overdue unfinished task",
        status="in_progress",
        due_date=(now - timedelta(days=2)).isoformat(),
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Overdue completed task",
        status="completed",
        due_date=(now - timedelta(days=1)).isoformat(),
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Future task",
        status="todo",
        due_date=(now + timedelta(days=5)).isoformat(),
    )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={"overdue_only": True},
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["id"] == overdue_open_task["id"]


def test_workspace_task_listing_supports_due_date_range(test_client):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-date-range@example.com",
    )

    workspace = create_workspace(test_client, token)

    project = create_project(
        test_client,
        token,
        workspace["id"],
    )

    now = datetime.now(UTC)

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Earlier task",
        due_date=(now - timedelta(days=5)).isoformat(),
    )

    expected_task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Task inside date range",
        due_date=(now + timedelta(days=1)).isoformat(),
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
        title="Later task",
        due_date=(now + timedelta(days=10)).isoformat(),
    )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={
            "due_after": now.isoformat(),
            "due_before": (
                now + timedelta(days=3)
            ).isoformat(),
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["id"] == expected_task["id"]


def test_workspace_task_listing_excludes_archived_projects_by_default(
    test_client,
):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-archived@example.com",
    )

    workspace = create_workspace(test_client, token)

    active_project = create_project(
        test_client,
        token,
        workspace["id"],
        name="Active Workspace Project",
    )

    archived_project = create_project(
        test_client,
        token,
        workspace["id"],
        name="Archived Workspace Project",
    )

    create_task(
        test_client,
        token,
        workspace["id"],
        active_project["id"],
        title="Active project task",
    )

    archived_task = create_task(
        test_client,
        token,
        workspace["id"],
        archived_project["id"],
        title="Archived project task",
    )

    archive_response = test_client.post(
        (
            f"/api/v1/workspaces/{workspace['id']}"
            f"/projects/{archived_project['id']}/archive"
        ),
        headers=auth_headers(token),
    )

    assert archive_response.status_code == 200

    default_response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        headers=auth_headers(token),
    )

    assert default_response.status_code == 200
    assert default_response.json()["total"] == 1

    archived_response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={"include_archived_projects": True},
        headers=auth_headers(token),
    )

    assert archived_response.status_code == 200

    archived_data = archived_response.json()

    assert archived_data["total"] == 2

    archived_task_ids = {
        task["id"]
        for task in archived_data["items"]
    }

    assert archived_task["id"] in archived_task_ids


def test_non_member_cannot_list_workspace_tasks(test_client):
    _, owner_token = register_and_login(
        test_client,
        email="workspace-tasks-isolation-owner@example.com",
    )

    _, outsider_token = register_and_login(
        test_client,
        email="workspace-tasks-isolation-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    project = create_project(
        test_client,
        owner_token,
        workspace["id"],
    )

    create_task(
        test_client,
        owner_token,
        workspace["id"],
        project["id"],
    )

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_workspace_task_listing_rejects_project_from_another_workspace(
    test_client,
):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-project-isolation@example.com",
    )

    first_workspace = create_workspace(test_client, token)

    second_workspace = create_workspace(test_client, token)

    second_project = create_project(
        test_client,
        token,
        second_workspace["id"],
    )

    response = test_client.get(
        workspace_tasks_url(first_workspace["id"]),
        params={"project_id": second_project["id"]},
        headers=auth_headers(token),
    )

    assert response.status_code == 404


def test_workspace_task_listing_rejects_conflicting_assignment_filters(
    test_client,
):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-invalid-assignment@example.com",
    )

    workspace = create_workspace(test_client, token)

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={
            "assigned_to": str(uuid4()),
            "unassigned_only": True,
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_workspace_task_listing_rejects_invalid_due_date_range(
    test_client,
):
    _, token = register_and_login(
        test_client,
        email="workspace-tasks-invalid-date@example.com",
    )

    workspace = create_workspace(test_client, token)

    now = datetime.now(UTC)

    response = test_client.get(
        workspace_tasks_url(workspace["id"]),
        params={
            "due_after": (
                now + timedelta(days=5)
            ).isoformat(),
            "due_before": (
                now + timedelta(days=1)
            ).isoformat(),
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 422
    assert "due_after cannot be later than due_before" in (
        response.json()["detail"]
    )


# ---------------------------------------------------------------------------
# Task activity events
# ---------------------------------------------------------------------------


def test_task_creation_records_activity_event(test_client, db_session):
    user, token = register_and_login(
        test_client,
        email="activity-task-create@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "task.created",
                ActivityEvent.resource_id == task["id"],
            )
        ).all()
    )

    assert len(events) == 1
    assert str(events[0].actor_id) == user["id"]
    assert events[0].resource_type == "task"
    assert events[0].event_metadata == {
        "project_id": project["id"],
    }


def test_task_update_records_changed_fields(test_client, db_session):
    user, token = register_and_login(
        test_client,
        email="activity-task-update@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])
    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={
            "title": "Activity Updated Task",
            "priority": "high",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    event = db_session.scalar(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "task.updated",
            ActivityEvent.resource_id == task["id"],
        )
    )

    assert event is not None
    assert str(event.actor_id) == user["id"]
    assert event.resource_type == "task"
    assert event.event_metadata == {
        "changed_fields": ["priority", "title"],
    }


def test_task_no_op_update_does_not_record_activity(
    test_client,
    db_session,
):
    _, token = register_and_login(
        test_client,
        email="activity-task-noop@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])
    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.patch(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        json={"title": task["title"]},
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    event = db_session.scalar(
        select(ActivityEvent).where(
            ActivityEvent.workspace_id == workspace["id"],
            ActivityEvent.event_type == "task.updated",
            ActivityEvent.resource_id == task["id"],
        )
    )

    assert event is None


def test_task_deletion_records_activity_event(test_client, db_session):
    user, token = register_and_login(
        test_client,
        email="activity-task-delete@example.com",
    )
    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])
    task = create_task(
        test_client,
        token,
        workspace["id"],
        project["id"],
    )

    response = test_client.delete(
        f"{task_url(workspace['id'], project['id'])}/{task['id']}",
        headers=auth_headers(token),
    )

    assert response.status_code == 204

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "task.deleted",
                ActivityEvent.resource_id == task["id"],
            )
        ).all()
    )

    assert len(events) == 1
    assert str(events[0].actor_id) == user["id"]
    assert events[0].resource_type == "task"
    assert events[0].event_metadata == {
        "project_id": project["id"],
    }


def test_failed_task_creation_does_not_record_activity(
    test_client,
    db_session,
):
    _, token = register_and_login(
        test_client,
        email="activity-task-failure-owner@example.com",
    )
    outsider, _ = register_and_login(
        test_client,
        email="activity-task-failure-outsider@example.com",
    )

    workspace = create_workspace(test_client, token)
    project = create_project(test_client, token, workspace["id"])

    response = test_client.post(
        task_url(workspace["id"], project["id"]),
        json={
            "title": "Invalid assignment task",
            "assigned_to": outsider["id"],
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 422

    events = list(
        db_session.scalars(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace["id"],
                ActivityEvent.event_type == "task.created",
            )
        ).all()
    )

    assert events == []
