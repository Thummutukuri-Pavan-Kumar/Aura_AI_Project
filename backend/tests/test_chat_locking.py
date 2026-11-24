
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.llm.dependencies import get_llm_provider
from app.llm.schemas import LLMRequest, LLMResponse
from app.modules.conversations.locking import (
    ChatTurnInProgressError,
    acquire_conversation_turn_lock,
)
from app.modules.conversations.models import Message


class NeverCalledProvider:
    """Provider used when a request should be rejected before generation."""

    def __init__(self) -> None:
        self.call_count = 0

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.call_count += 1
        return LLMResponse(
            content="Unexpected response",
            provider="test",
            model="test-model",
            response_id=str(uuid4()),
        )

    async def close(self) -> None:
        """Close the fake provider."""


def register_and_login(
    client: TestClient,
    *,
    email: str,
) -> str:
    """Register a user and return an access token."""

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

    return login.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_chat_conversation(
    client: TestClient,
    token: str,
) -> tuple[str, str]:
    """Create a workspace and conversation for the API test."""

    workspace_response = client.post(
        "/api/v1/workspaces",
        json={"name": "Chat Lock Test Workspace"},
        headers=auth_headers(token),
    )
    assert workspace_response.status_code == 201, workspace_response.text

    workspace_id = workspace_response.json()["id"]

    conversation_response = client.post(
        f"/api/v1/workspaces/{workspace_id}/conversations",
        json={
            "title": "Lock integration test",
            "visibility": "private",
        },
        headers=auth_headers(token),
    )
    assert conversation_response.status_code == 201, (
        conversation_response.text
    )

    conversation_id = conversation_response.json()["id"]

    return workspace_id, conversation_id


def test_lock_prevents_second_connection_from_acquiring_same_conversation(
    test_engine: Engine,
) -> None:
    """Only one database connection can own a conversation lock."""

    conversation_id = uuid4()

    with (
        test_engine.connect() as first_connection,
        test_engine.connect() as second_connection,
    ):
        first_lock = acquire_conversation_turn_lock(
            first_connection,
            conversation_id,
        )

        with pytest.raises(ChatTurnInProgressError):
            acquire_conversation_turn_lock(
                second_connection,
                conversation_id,
            )

        first_lock.release()

        second_lock = acquire_conversation_turn_lock(
            second_connection,
            conversation_id,
        )
        second_lock.release()


def test_different_conversations_can_be_locked_simultaneously(
    test_engine: Engine,
) -> None:
    """Locks for different conversations do not block one another."""

    with (
        test_engine.connect() as first_connection,
        test_engine.connect() as second_connection,
    ):
        first_lock = acquire_conversation_turn_lock(
            first_connection,
            uuid4(),
        )
        second_lock = acquire_conversation_turn_lock(
            second_connection,
            uuid4(),
        )

        first_lock.release()
        second_lock.release()


def test_owned_connection_lock_releases_after_exception(
    test_engine: Engine,
) -> None:
    """The context manager releases its lock when an exception occurs."""

    conversation_id = uuid4()

    with test_engine.connect() as contender_connection:
        with pytest.raises(RuntimeError):
            with acquire_conversation_turn_lock(
                test_engine,
                conversation_id,
            ):
                with pytest.raises(ChatTurnInProgressError):
                    acquire_conversation_turn_lock(
                        contender_connection,
                        conversation_id,
                    )

                raise RuntimeError("Simulated generation failure.")

        retry_lock = acquire_conversation_turn_lock(
            contender_connection,
            conversation_id,
        )
        retry_lock.release()


def test_chat_endpoint_returns_conflict_when_lock_is_held(
    test_client: TestClient,
    db_session: Session,
    test_engine: Engine,
) -> None:
    """The API rejects another request without persisting its message."""

    token = register_and_login(
        test_client,
        email="chat-lock-conflict@example.com",
    )

    workspace_id, conversation_id = create_chat_conversation(
        test_client,
        token,
    )

    provider = NeverCalledProvider()
    test_client.app.dependency_overrides[get_llm_provider] = (
        lambda: provider
    )

    with test_engine.connect() as lock_connection:
        held_lock = acquire_conversation_turn_lock(
            lock_connection,
            UUID(conversation_id),
        )

        try:
            response = test_client.post(
                (
                    f"/api/v1/workspaces/{workspace_id}/conversations/"
                    f"{conversation_id}/messages"
                ),
                json={"content": "This request should be rejected."},
                headers=auth_headers(token),
            )

            assert response.status_code == 409
            assert provider.call_count == 0

            messages = list(
                db_session.scalars(
                    select(Message).where(
                        Message.conversation_id == conversation_id
                    )
                ).all()
            )

            assert messages == []

        finally:
            held_lock.release()
