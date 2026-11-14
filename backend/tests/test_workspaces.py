from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember


def register_and_login(
    client,
    *,
    email: str,
) -> tuple[dict, str]:
    """Register a test user and return their profile and access token."""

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
    """Build an authorization header for a test user."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(
    client,
    token: str,
    *,
    name: str = "Engineering Workspace",
) -> dict:
    """Create a workspace through the public API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": name},
        headers=auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


def test_create_workspace_creates_owner_membership(
    test_client,
    db_session: Session,
):
    """Workspace creation must create exactly one owner membership."""

    user, token = register_and_login(
        test_client,
        email="workspace-owner@example.com",
    )

    workspace_data = create_workspace(
        test_client,
        token,
    )

    workspace = db_session.get(
        Workspace,
        workspace_data["id"],
    )

    assert workspace is not None
    assert workspace.name == "Engineering Workspace"
    assert str(workspace.owner_id) == user["id"]

    # Fetch all owner memberships for this workspace.
    owner_memberships = list(
        db_session.scalars(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.role == "owner",
            )
        ).all()
    )

    # Exactly one owner membership must exist.
    assert len(owner_memberships) == 1

    # The owner membership must belong to Workspace.owner_id.
    assert owner_memberships[0].user_id == workspace.owner_id
    assert owner_memberships[0].role == "owner"


def test_create_workspace_requires_authentication(test_client):
    """Anonymous users must not create workspaces."""

    response = test_client.post(
        "/api/v1/workspaces",
        json={"name": "Unauthorized Workspace"},
    )

    assert response.status_code == 401


def test_create_workspace_rejects_blank_name(
    test_client,
):
    """Workspace names containing only whitespace must be rejected."""

    _, token = register_and_login(
        test_client,
        email="blank-name@example.com",
    )

    response = test_client.post(
        "/api/v1/workspaces",
        json={"name": "   "},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_list_workspaces_returns_only_user_memberships(
    test_client,
):
    """Users must only see workspaces they belong to."""

    _, first_token = register_and_login(
        test_client,
        email="first-user@example.com",
    )
    _, second_token = register_and_login(
        test_client,
        email="second-user@example.com",
    )

    first_workspace = create_workspace(
        test_client,
        first_token,
        name="First Workspace",
    )
    create_workspace(
        test_client,
        second_token,
        name="Second Workspace",
    )

    response = test_client.get(
        "/api/v1/workspaces",
        headers=auth_headers(first_token),
    )

    assert response.status_code == 200

    data = response.json()

    workspace_ids = {item["id"] for item in data["items"]}

    assert first_workspace["id"] in workspace_ids
    assert len(data["items"]) == 2
    assert data["total"] == 2


def test_list_workspaces_supports_pagination(test_client):
    """Workspace listing must support limit and offset."""

    _, token = register_and_login(
        test_client,
        email="pagination@example.com",
    )

    for index in range(3):
        create_workspace(
            test_client,
            token,
            name=f"Workspace {index}",
        )

    response = test_client.get(
        "/api/v1/workspaces?limit=1&offset=1",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["total"] == 4


def test_workspace_member_can_retrieve_workspace(test_client):
    """Workspace owners must be able to retrieve their workspace."""

    _, token = register_and_login(
        test_client,
        email="retrieve@example.com",
    )

    workspace = create_workspace(
        test_client,
        token,
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == workspace["id"]


def test_non_member_cannot_access_workspace(test_client):
    """A user must not access another user's workspace."""

    _, owner_token = register_and_login(
        test_client,
        email="isolation-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="isolation-outsider@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}",
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_workspace_update_allowed_for_owner(test_client):
    """Workspace owners must be allowed to update workspace names."""

    _, token = register_and_login(
        test_client,
        email="update-owner@example.com",
    )

    workspace = create_workspace(
        test_client,
        token,
    )

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Updated Workspace"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Workspace"


def test_workspace_update_rejected_for_member(
    test_client,
    db_session: Session,
):
    """Regular members must not update workspace information."""

    _, owner_token = register_and_login(
        test_client,
        email="member-owner@example.com",
    )
    member_data, member_token = register_and_login(
        test_client,
        email="workspace-member@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    membership = db_session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace["id"],
            WorkspaceMember.user_id == member_data["id"],
        )
    )

    assert membership is None

    member = db_session.get(User, member_data["id"])
    assert member is not None

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member.id,
            role="member",
        )
    )
    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Unauthorized Update"},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_admin_can_update_workspace(
    test_client,
    db_session: Session,
):
    """Workspace admins must be allowed to update workspace names."""

    _, owner_token = register_and_login(
        test_client,
        email="admin-owner@example.com",
    )
    admin_data, admin_token = register_and_login(
        test_client,
        email="workspace-admin@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    admin = db_session.get(User, admin_data["id"])
    assert admin is not None

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=admin.id,
            role="admin",
        )
    )
    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Admin Updated Workspace"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Admin Updated Workspace"


def test_workspace_members_endpoint_hides_password_hashes(
    test_client,
):
    """Member listing must expose safe user information only."""

    owner_data, owner_token = register_and_login(
        test_client,
        email="members-owner@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/members",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["user_id"] == owner_data["id"]
    assert data["items"][0]["email"] == owner_data["email"]
    assert data["items"][0]["role"] == "owner"

    assert "hashed_password" not in data["items"][0]
    assert "password" not in data["items"][0]


@pytest.mark.parametrize(
    "query",
    [
        "?limit=0",
        "?limit=101",
        "?offset=-1",
    ],
)
def test_list_workspaces_rejects_invalid_pagination(
    test_client,
    query: str,
):
    """Invalid pagination parameters must be rejected."""

    _, token = register_and_login(
        test_client,
        email="invalid-pagination@example.com",
    )

    response = test_client.get(
        f"/api/v1/workspaces{query}",
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_workspace_update_rejects_non_member(
    test_client,
):
    """Non-members must not update a workspace."""

    _, owner_token = register_and_login(
        test_client,
        email="patch-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="patch-outsider@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Unauthorized"},
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_workspace_members_endpoint_rejects_non_member(
    test_client,
):
    """Non-members must not enumerate another workspace's members."""

    _, owner_token = register_and_login(
        test_client,
        email="list-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="list-outsider@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/members",
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_unknown_workspace_returns_not_found(test_client):
    """Unknown workspace identifiers must return 404."""

    _, token = register_and_login(
        test_client,
        email="unknown-workspace@example.com",
    )

    response = test_client.get(
        f"/api/v1/workspaces/{uuid4()}",
        headers=auth_headers(token),
    )

    assert response.status_code == 404


def test_workspace_members_endpoint_supports_pagination(
    test_client,
    db_session: Session,
):
    """Workspace member listing must support limit and offset."""

    _, owner_token = register_and_login(
        test_client,
        email="members-pagination-owner@example.com",
    )

    first_member_data, _ = register_and_login(
        test_client,
        email="members-pagination-first@example.com",
    )

    second_member_data, _ = register_and_login(
        test_client,
        email="members-pagination-second@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
        name="Member Pagination Workspace",
    )

    for member_data in (first_member_data, second_member_data):
        db_session.add(
            WorkspaceMember(
                workspace_id=workspace["id"],
                user_id=member_data["id"],
                role="member",
            )
        )

    db_session.commit()

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/members?limit=2&offset=1",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 2
    assert data["total"] == 3


@pytest.mark.parametrize(
    "query",
    [
        "?limit=0",
        "?limit=101",
        "?offset=-1",
    ],
)
def test_workspace_members_endpoint_rejects_invalid_pagination(
    test_client,
    query: str,
):
    """Invalid member pagination parameters must be rejected."""

    _, token = register_and_login(
        test_client,
        email="invalid-member-pagination@example.com",
    )

    workspace = create_workspace(
        test_client,
        token,
    )

    response = test_client.get(
        f"/api/v1/workspaces/{workspace['id']}/members{query}",
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_owner_can_add_workspace_member(
    test_client,
):
    """Workspace owners can add existing users as members."""

    _, owner_token = register_and_login(
        test_client,
        email="add-member-owner@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="add-member-user@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": member_data["email"]},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 201

    data = response.json()

    assert data["user_id"] == member_data["id"]
    assert data["email"] == member_data["email"]
    assert data["role"] == "member"
    assert "hashed_password" not in data
    assert "password" not in data


def test_admin_can_add_workspace_member(
    test_client,
    db_session: Session,
):
    """Workspace admins can add existing users as members."""

    _, owner_token = register_and_login(
        test_client,
        email="add-admin-owner@example.com",
    )
    admin_data, admin_token = register_and_login(
        test_client,
        email="add-admin-user@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="add-admin-member@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    admin = db_session.get(User, admin_data["id"])
    assert admin is not None

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=admin.id,
            role="admin",
        )
    )
    db_session.commit()

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": member_data["email"]},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == member_data["id"]
    assert response.json()["role"] == "member"


def test_regular_member_cannot_add_workspace_member(
    test_client,
    db_session: Session,
):
    """Regular workspace members cannot add other users."""

    _, owner_token = register_and_login(
        test_client,
        email="add-forbidden-owner@example.com",
    )
    member_data, member_token = register_and_login(
        test_client,
        email="add-forbidden-member@example.com",
    )
    target_data, _ = register_and_login(
        test_client,
        email="add-forbidden-target@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member_data["id"],
            role="member",
        )
    )
    db_session.commit()

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": target_data["email"]},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_non_member_cannot_add_workspace_member(
    test_client,
):
    """Non-members cannot add users to another workspace."""

    _, owner_token = register_and_login(
        test_client,
        email="add-outsider-owner@example.com",
    )
    _, outsider_token = register_and_login(
        test_client,
        email="add-outsider-user@example.com",
    )
    target_data, _ = register_and_login(
        test_client,
        email="add-outsider-target@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": target_data["email"]},
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_add_workspace_member_rejects_unknown_user(
    test_client,
):
    """Unknown email addresses must return 404."""

    _, owner_token = register_and_login(
        test_client,
        email="add-unknown-owner@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "unknown-user@example.com"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 404


def test_add_workspace_member_rejects_inactive_user(
    test_client,
    db_session: Session,
):
    """Inactive users cannot be added to a workspace."""

    _, owner_token = register_and_login(
        test_client,
        email="add-inactive-owner@example.com",
    )
    inactive_data, _ = register_and_login(
        test_client,
        email="add-inactive-user@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    inactive_user = db_session.get(User, inactive_data["id"])
    assert inactive_user is not None

    inactive_user.is_active = False
    db_session.commit()

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": inactive_data["email"]},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 404


def test_add_workspace_member_rejects_duplicate_membership(
    test_client,
):
    """Adding an existing workspace member must return 409."""

    _, owner_token = register_and_login(
        test_client,
        email="add-duplicate-owner@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="add-duplicate-user@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    first_response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": member_data["email"]},
        headers=auth_headers(owner_token),
    )

    assert first_response.status_code == 201

    second_response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": member_data["email"]},
        headers=auth_headers(owner_token),
    )

    assert second_response.status_code == 409


def test_add_workspace_member_rejects_invalid_email(
    test_client,
):
    """Invalid email addresses must fail request validation."""

    _, owner_token = register_and_login(
        test_client,
        email="add-invalid-email-owner@example.com",
    )

    workspace = create_workspace(
        test_client,
        owner_token,
    )

    response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "not-a-valid-email"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Workspace member role update API tests
# ---------------------------------------------------------------------------


def test_owner_can_promote_member_to_admin(
    test_client,
    db_session: Session,
):
    """Workspace owners can promote regular members to admins."""

    _, owner_token = register_and_login(
        test_client,
        email="role-promote-owner@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="role-promote-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member_data["id"],
            role="member",
        )
    )
    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_data['id']}/role",
        json={"role": "admin"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_owner_can_demote_admin_to_member(
    test_client,
    db_session: Session,
):
    """Workspace owners can demote admins to regular members."""

    _, owner_token = register_and_login(
        test_client,
        email="role-demote-owner@example.com",
    )
    admin_data, _ = register_and_login(
        test_client,
        email="role-demote-admin@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=admin_data["id"],
            role="admin",
        )
    )
    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{admin_data['id']}/role",
        json={"role": "member"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "member"


def test_admin_cannot_update_workspace_member_role(
    test_client,
    db_session: Session,
):
    """Admins cannot change other members' roles."""

    _, owner_token = register_and_login(
        test_client,
        email="role-admin-owner@example.com",
    )
    admin_data, admin_token = register_and_login(
        test_client,
        email="role-admin-user@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="role-admin-target@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    for user_data, role in (
        (admin_data, "admin"),
        (member_data, "member"),
    ):
        db_session.add(
            WorkspaceMember(
                workspace_id=workspace["id"],
                user_id=user_data["id"],
                role=role,
            )
        )

    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_data['id']}/role",
        json={"role": "admin"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 403


def test_member_cannot_update_workspace_member_role(
    test_client,
    db_session: Session,
):
    """Regular members cannot change workspace roles."""

    _, owner_token = register_and_login(
        test_client,
        email="role-member-owner@example.com",
    )
    member_data, member_token = register_and_login(
        test_client,
        email="role-member-user@example.com",
    )
    target_data, _ = register_and_login(
        test_client,
        email="role-member-target@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    for user_data in (member_data, target_data):
        db_session.add(
            WorkspaceMember(
                workspace_id=workspace["id"],
                user_id=user_data["id"],
                role="member",
            )
        )

    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{target_data['id']}/role",
        json={"role": "admin"},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_owner_cannot_change_own_role_through_api(
    test_client,
):
    """Workspace owners cannot change their own role."""

    owner_data, owner_token = register_and_login(
        test_client,
        email="role-self-owner@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{owner_data['id']}/role",
        json={"role": "admin"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 409


def test_role_update_rejects_invalid_role(
    test_client,
    db_session: Session,
):
    """The API must reject roles outside admin and member."""

    _, owner_token = register_and_login(
        test_client,
        email="role-invalid-owner@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="role-invalid-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member_data["id"],
            role="member",
        )
    )
    db_session.commit()

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_data['id']}/role",
        json={"role": "owner"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 422


def test_role_update_returns_404_for_missing_member(
    test_client,
):
    """Updating a user without workspace membership returns 404."""

    _, owner_token = register_and_login(
        test_client,
        email="role-missing-owner@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = test_client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{uuid4()}/role",
        json={"role": "admin"},
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Workspace member removal API tests
# ---------------------------------------------------------------------------


def test_owner_can_remove_workspace_member(
    test_client,
    db_session: Session,
):
    """Workspace owners can remove regular members."""

    _, owner_token = register_and_login(
        test_client,
        email="remove-owner@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="remove-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member_data["id"],
            role="member",
        )
    )
    db_session.commit()

    response = test_client.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_data['id']}",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 204

    membership = db_session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace["id"],
            WorkspaceMember.user_id == member_data["id"],
        )
    )

    assert membership is None


def test_admin_can_remove_regular_workspace_member(
    test_client,
    db_session: Session,
):
    """Admins can remove regular members."""

    _, owner_token = register_and_login(
        test_client,
        email="remove-admin-owner@example.com",
    )
    admin_data, admin_token = register_and_login(
        test_client,
        email="remove-admin-user@example.com",
    )
    member_data, _ = register_and_login(
        test_client,
        email="remove-admin-target@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    for user_data, role in (
        (admin_data, "admin"),
        (member_data, "member"),
    ):
        db_session.add(
            WorkspaceMember(
                workspace_id=workspace["id"],
                user_id=user_data["id"],
                role=role,
            )
        )

    db_session.commit()

    response = test_client.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_data['id']}",
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 204


def test_admin_cannot_remove_another_admin(
    test_client,
    db_session: Session,
):
    """Admins cannot remove other admins."""

    _, owner_token = register_and_login(
        test_client,
        email="remove-admin-restriction-owner@example.com",
    )
    first_admin_data, first_admin_token = register_and_login(
        test_client,
        email="remove-first-admin@example.com",
    )
    second_admin_data, _ = register_and_login(
        test_client,
        email="remove-second-admin@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    for user_data in (first_admin_data, second_admin_data):
        db_session.add(
            WorkspaceMember(
                workspace_id=workspace["id"],
                user_id=user_data["id"],
                role="admin",
            )
        )

    db_session.commit()

    response = test_client.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/{second_admin_data['id']}",
        headers=auth_headers(first_admin_token),
    )

    assert response.status_code == 403


def test_workspace_owner_cannot_be_removed_through_api(
    test_client,
):
    """The workspace owner cannot be removed from the workspace."""

    owner_data, owner_token = register_and_login(
        test_client,
        email="remove-protected-owner@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = test_client.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/{owner_data['id']}",
        headers=auth_headers(owner_token),
    )

    assert response.status_code == 409
