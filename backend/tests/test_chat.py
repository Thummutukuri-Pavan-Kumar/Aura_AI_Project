
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.llm.dependencies import get_llm_provider
from app.llm.exceptions import LLMTimeoutError
from app.llm.schemas import LLMRequest, LLMResponse
from app.modules.conversations.models import Message
from app.modules.workspaces.models import WorkspaceMember


class FakeLLMProvider:
    """Deterministic provider for chat API tests."""

    def __init__(self, error: Exception | None = None) -> None:
        self.requests: list[LLMRequest] = []
        self.error = error

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)

        if self.error is not None:
            raise self.error

        return LLMResponse(
            content=f"Test assistant response {len(self.requests)}",
            provider="test",
            model="test-model",
            response_id=str(uuid4()),
            input_tokens=12,
            output_tokens=8,
        )

    async def close(self) -> None:
        """Close the fake provider."""


def register_and_login(
    client: TestClient,
    *,
    email: str,
) -> tuple[dict, str]:
    """Register a user and return their profile and access token."""

    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert registration.status_code == 201, registration.text

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert login.status_code == 200, login.text

    return registration.json()["user"], login.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    """Build an authorization header."""

    return {"Authorization": f"Bearer {token}"}


def create_workspace(client: TestClient, token: str) -> dict:
    """Create a workspace for a test user."""

    response = client.post(
        "/api/v1/workspaces",
        json={"name": "Chat Test Workspace"},
        headers=auth_headers(token),
    )
    assert response.status_code == 201, response.text

    return response.json()


def create_conversation(
    client: TestClient,
    token: str,
    workspace_id: str,
    *,
    visibility: str = "private",
) -> dict:
    """Create a conversation for a test user."""

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/conversations",
        json={
            "title": "Chat integration test",
            "visibility": visibility,
        },
        headers=auth_headers(token),
    )
    assert response.status_code == 201, response.text

    return response.json()


def chat_url(workspace_id: str, conversation_id: str) -> str:
    """Build the chat endpoint URL."""

    return (
        f"/api/v1/workspaces/{workspace_id}/conversations/"
        f"{conversation_id}/messages"
    )


def install_fake_provider(
    client: TestClient,
    provider: FakeLLMProvider,
) -> None:
    """Override the application provider dependency."""

    client.app.dependency_overrides[get_llm_provider] = lambda: provider


def test_chat_persists_user_and_assistant_messages(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="chat-success@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "  Explain Python decorators.  "},
        headers=auth_headers(token),
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["user_message"]["role"] == "user"
    assert data["user_message"]["content"] == "Explain Python decorators."
    assert data["assistant_message"]["role"] == "assistant"
    assert data["assistant_message"]["content"] == (
        "Test assistant response 1"
    )
    assert data["assistant_message"]["provider"] == "test"
    assert data["assistant_message"]["model"] == "test-model"
    assert data["assistant_message"]["prompt_tokens"] == 12
    assert data["assistant_message"]["completion_tokens"] == 8

    assert len(provider.requests) == 1
    assert len(provider.requests[0].messages) == 1
    assert provider.requests[0].messages[0].role == "user"


def test_chat_includes_previous_conversation_history(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="chat-history@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    url = chat_url(workspace["id"], conversation["id"])
    headers = auth_headers(token)

    first_response = test_client.post(
        url,
        json={"content": "My name is Alex."},
        headers=headers,
    )
    assert first_response.status_code == 201, first_response.text

    second_response = test_client.post(
        url,
        json={"content": "What is my name?"},
        headers=headers,
    )
    assert second_response.status_code == 201, second_response.text

    second_request = provider.requests[1]

    assert len(second_request.messages) == 3
    assert [
        (message.role, message.content)
        for message in second_request.messages
    ] == [
        ("user", "My name is Alex."),
        ("assistant", "Test assistant response 1"),
        ("user", "What is my name?"),
    ]


def test_workspace_member_can_chat_in_shared_conversation(
    test_client: TestClient,
    db_session: Session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="chat-shared-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="chat-shared-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member["id"],
            role="member",
        )
    )
    db_session.commit()

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        visibility="workspace",
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "Hello from a workspace member."},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 201, response.text
    assert response.json()["user_message"]["content"] == (
        "Hello from a workspace member."
    )


def test_workspace_member_cannot_chat_in_another_users_private_conversation(
    test_client: TestClient,
    db_session: Session,
):
    owner, owner_token = register_and_login(
        test_client,
        email="chat-private-owner@example.com",
    )
    member, member_token = register_and_login(
        test_client,
        email="chat-private-member@example.com",
    )

    workspace = create_workspace(test_client, owner_token)

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace["id"],
            user_id=member["id"],
            role="member",
        )
    )
    db_session.commit()

    conversation = create_conversation(
        test_client,
        owner_token,
        workspace["id"],
        visibility="private",
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "Try to access this private conversation."},
        headers=auth_headers(member_token),
    )

    assert response.status_code == 404
    assert provider.requests == []


def test_archived_conversation_rejects_new_messages(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="chat-archived@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    archive_response = test_client.post(
        f"/api/v1/workspaces/{workspace['id']}/conversations/"
        f"{conversation['id']}/archive",
        headers=auth_headers(token),
    )
    assert archive_response.status_code == 200

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "This should not be processed."},
        headers=auth_headers(token),
    )

    assert response.status_code == 409
    assert provider.requests == []


def test_missing_provider_returns_service_unavailable(
    test_client: TestClient,
):
    _, token = register_and_login(
        test_client,
        email="chat-no-provider@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "Hello."},
        headers=auth_headers(token),
    )

    assert response.status_code == 503


def test_provider_timeout_preserves_user_message(
    test_client: TestClient,
    db_session: Session,
):
    _, token = register_and_login(
        test_client,
        email="chat-provider-timeout@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider(
        error=LLMTimeoutError("Simulated provider timeout.")
    )
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "Please preserve this message."},
        headers=auth_headers(token),
    )

    assert response.status_code == 504
    assert len(provider.requests) == 1

    messages = list(
        db_session.scalars(
            select(Message)
            .where(
                Message.conversation_id == conversation["id"],
            )
            .order_by(Message.message_number)
        ).all()
    )

    assert len(messages) == 1
    assert messages[0].role == "user"
    assert messages[0].content == "Please preserve this message."


def test_chat_rejects_blank_message(test_client: TestClient):
    _, token = register_and_login(
        test_client,
        email="chat-blank-message@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "    "},
        headers=auth_headers(token),
    )

    assert response.status_code == 422
    assert provider.requests == []


@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
    ],
)
def test_chat_rejects_empty_content(
    test_client: TestClient,
    content: str,
):
    _, token = register_and_login(
        test_client,
        email=f"chat-empty-{uuid4()}@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": content},
        headers=auth_headers(token),
    )

    assert response.status_code == 422
    assert provider.requests == []
def test_oversized_message_returns_413_without_persisting(
    test_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = register_and_login(
        test_client,
        email="chat-oversized@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    monkeypatch.setattr(settings, "llm_max_input_tokens", 100)
    monkeypatch.setattr(settings, "llm_token_safety_margin", 0.0)

    response = test_client.post(
        chat_url(workspace["id"], conversation["id"]),
        json={"content": "AURA " * 2_000},
        headers=auth_headers(token),
    )

    assert response.status_code == 413
    assert provider.requests == []

    messages = list(
        db_session.scalars(
            select(Message).where(
                Message.conversation_id == conversation["id"],
            )
        ).all()
    )

    assert messages == []


def test_chat_trims_old_history_to_fit_input_budget(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = register_and_login(
        test_client,
        email="chat-token-trimming@example.com",
    )
    workspace = create_workspace(test_client, token)
    conversation = create_conversation(
        test_client,
        token,
        workspace["id"],
    )

    provider = FakeLLMProvider()
    install_fake_provider(test_client, provider)

    url = chat_url(workspace["id"], conversation["id"])
    headers = auth_headers(token)

    first_response = test_client.post(
        url,
        json={"content": "Old question " * 100},
        headers=headers,
    )
    assert first_response.status_code == 201, first_response.text

    second_response = test_client.post(
        url,
        json={"content": "Current question"},
        headers=headers,
    )
    assert second_response.status_code == 201, second_response.text

    # Restrict the next request to a budget that accommodates the
    # current user message and instructions but not the old turn.
    from app.llm.context import estimate_request_tokens
    from app.llm.schemas import LLMMessage
    from app.modules.conversations.chat_service import CHAT_INSTRUCTIONS

    current_message = LLMMessage(
        role="user",
        content="Final question",
    )

    current_only_tokens = estimate_request_tokens(
        [current_message],
        instructions=CHAT_INSTRUCTIONS,
        encoding_name=settings.llm_tokenizer_encoding,
    )

    monkeypatch.setattr(
        settings,
        "llm_max_input_tokens",
        current_only_tokens + 5,
    )
    monkeypatch.setattr(settings, "llm_token_safety_margin", 0.0)

    third_response = test_client.post(
        url,
        json={"content": "Final question"},
        headers=headers,
    )

    assert third_response.status_code == 201, third_response.text

    third_request = provider.requests[2]

    assert [
        (message.role, message.content)
        for message in third_request.messages
    ] == [
        ("user", "Final question"),
    ]