from uuid import uuid4

from sqlalchemy.orm import Session

from app.modules.conversations.models import Message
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

    return registration.json()["user"], login.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    """Build an authorization header."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client, token: str) -> dict:
    """Create a workspace through the API."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Conversation Test Workspace"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201, response.text

    return response.json()


def add_workspace_member(
    db_session: Session,
    *,
    workspace_id: str,
    user_id: str,
    role: str = "member",
) -> None:
    """Add an existing user to a workspace."""

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace_id,
            user_id=user_id,
            role=role,
        )
    )
    db_session.commit()


def conversation_url(workspace_id: str) -> str:
    """Build the conversation collection URL."""

    return f"/api/v1/workspaces/{workspace_id}/conversations"


def create_conversation(
    client,
    token: str,
    workspace_id: str,
    *,
    title: str = "Test conversation",
    visibility: str = "private",
) -> dict:
    """Create a conversation through the API."""

    response = client.post(
        conversation_url(workspace_id),
        json={
            "title": title,
            "visibility": visibility,
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 201, response.text

    return response.json()


# ---------------------------------------------------------------------------
# Conversation creation
# ---------------------------------------------------------------------------


def test_workspace_member_can_create_private_conversation(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-create-owner@example.com",
    )
    workspace = create_workspace(test_client, token)

    response = test_client.post(
        conversation_url(workspace["id"]),
        json={"title": "  Private planning  "},
        headers=auth_headers(token),
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Private planning"
    assert data["visibility"] == "private"
    assert data["is_archived"] is False


def test_workspace_member_can_create_workspace_conversation(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-shared-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-shared-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        member_token,
        workspace["id"],
        visibility="workspace",
    )

    assert conversation["created_by"] == member["id"]
    assert conversation["visibility"] == "workspace"


def test_conversation_creation_requires_authentication(test_client):
    response = test_client.post(
        conversation_url(str(uuid4())),
        json={"title": "Unauthorized"},
    )

    assert response.status_code == 401


def test_non_member_cannot_create_conversation(test_client):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-nonmember-owner@example.com",
    )

    _, outsider_token = register_and_login(
        test_client,
        email="conversation-nonmember-outsider@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    response = test_client.post(
        conversation_url(workspace["id"]),
        json={"title": "Not allowed"},
        headers=auth_headers(outsider_token),
    )

    assert response.status_code == 404


def test_conversation_creation_rejects_blank_title(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-blank-title@example.com",
    )

    workspace = create_workspace(test_client, token)

    response = test_client.post(
        conversation_url(workspace["id"]),
        json={"title": "   "},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Conversation retrieval and listing
# ---------------------------------------------------------------------------


def test_creator_can_list_private_and_shared_conversations(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-list-owner@example.com",
    )

    workspace = create_workspace(test_client, token)

    create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    create_conversation(
        test_client,
        token,
        workspace["id"],
        title="Shared",
        visibility="workspace",
    )

    response = test_client.get(
        conversation_url(workspace["id"]),
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["items"]) == 2


def test_member_sees_only_workspace_visible_conversations(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-list-privacy-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-list-privacy-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        title="Owner private",
    )

    create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        title="Workspace shared",
        visibility="workspace",
    )

    response = test_client.get(
        conversation_url(workspace["id"]),
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Workspace shared"


def test_creator_can_retrieve_private_conversation(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-get-owner@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == conversation["id"]


def test_member_cannot_retrieve_another_users_private_conversation(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-private-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-private-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
    )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 404


def test_workspace_member_can_retrieve_shared_conversation(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-shared-get-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-shared-get-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        visibility="workspace",
    )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200


def test_workspace_admin_cannot_bypass_private_conversation_privacy(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-private-admin-owner@example.com",
    )

    admin, admin_token = register_and_login(
        test_client,
        email="conversation-private-admin@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=admin["id"],
        role="admin",
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
    )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 404


def test_conversation_retrieval_is_workspace_scoped(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-workspace-scope@example.com",
    )

    first_workspace = create_workspace(test_client, token)

    second_workspace_response = test_client.post(
        "/api/v1/workspaces",
        json={"name": "Second Conversation Workspace"},
        headers=auth_headers(token),
    )

    assert second_workspace_response.status_code == 201

    second_workspace = second_workspace_response.json()

    conversation = create_conversation(
        test_client,
        token,
        first_workspace["id"],
    )

    response = test_client.get(
        f"{conversation_url(second_workspace['id'])}/{conversation['id']}",
        headers=auth_headers(token),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Conversation updates
# ---------------------------------------------------------------------------


def test_creator_can_update_conversation_title_and_visibility(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-update-owner@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.patch(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        json={
            "title": "Updated title",
            "visibility": "workspace",
        },
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated title"
    assert response.json()["visibility"] == "workspace"


def test_non_creator_cannot_update_shared_conversation(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-update-shared-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-update-shared-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        visibility="workspace",
    )

    response = test_client.patch(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        json={"title": "Unauthorized rename"},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 403


def test_conversation_update_rejects_empty_payload(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-empty-update@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.patch(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        json={},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_conversation_update_rejects_null_title(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-null-title@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.patch(
        f"{conversation_url(workspace['id'])}/{conversation['id']}",
        json={"title": None},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Conversation archiving
# ---------------------------------------------------------------------------


def test_creator_can_archive_conversation(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-archive-owner@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.post(
        f"{conversation_url(workspace['id'])}/{conversation['id']}/archive",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True


def test_archived_conversation_is_hidden_from_default_list(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-archive-list@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    archive_response = test_client.post(
        f"{conversation_url(workspace['id'])}/{conversation['id']}/archive",
        headers=auth_headers(token),
    )

    assert archive_response.status_code == 200

    default_response = test_client.get(
        conversation_url(workspace["id"]),
        headers=auth_headers(token),
    )

    archived_response = test_client.get(
        f"{conversation_url(workspace['id'])}?include_archived=true",
        headers=auth_headers(token),
    )

    assert default_response.status_code == 200
    assert default_response.json()["total"] == 0
    assert archived_response.json()["total"] == 1


# ---------------------------------------------------------------------------
# Message history
# ---------------------------------------------------------------------------


def test_workspace_member_can_read_shared_message_history(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-messages-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-messages-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        visibility="workspace",
    )

    db_session.add_all(
        [
            Message(
                conversation_id=conversation["id"],
                role="user",
                content="Hello AURA",
            ),
            Message(
                conversation_id=conversation["id"],
                role="assistant",
                content="Hello. How can I help?",
            ),
        ]
    )

    db_session.commit()

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}/messages",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2

    assert [
        item["role"] for item in response.json()["items"]
    ] == [
        "user",
        "assistant",
    ]


def test_non_creator_cannot_read_private_message_history(
    test_client,
    db_session,
):
    _, owner_token = register_and_login(
        test_client,
        email="conversation-private-messages-owner@example.com",
    )

    member, member_token = register_and_login(
        test_client,
        email="conversation-private-messages-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    add_workspace_member(
        db_session,
        workspace_id=workspace["id"],
        user_id=member["id"],
    )

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
    )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}/messages",
        headers=auth_headers(member_token),
    )

    assert response.status_code == 404


def test_message_history_supports_pagination(test_client, db_session):
    _, token = register_and_login(
        test_client,
        email="conversation-message-pagination@example.com",
    )

    workspace = create_workspace(test_client, token)

    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    db_session.add_all(
        [
            Message(
                conversation_id=conversation["id"],
                role="user",
                content=f"Message {number}",
            )
            for number in range(3)
        ]
    )

    db_session.commit()

    response = test_client.get(
        f"{conversation_url(workspace['id'])}/{conversation['id']}/messages"
        "?limit=2&offset=0",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2


# ---------------------------------------------------------------------------
# Conversation pagination
# ---------------------------------------------------------------------------


def test_conversation_list_supports_pagination(test_client):
    _, token = register_and_login(
        test_client,
        email="conversation-pagination@example.com",
    )

    workspace = create_workspace(test_client, token)

    for number in range(3):
        create_conversation(
            test_client,
            token,
            workspace["id"],
            title=f"Conversation {number}",
        )

    response = test_client.get(
        f"{conversation_url(workspace['id'])}?limit=2&offset=0",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2