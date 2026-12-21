"""Unit tests for workspace member role updates and removal."""

from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.activity.models import ActivityEvent
from app.modules.auth.service import register_user
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember
from app.modules.workspaces.service import (
    WorkspaceMemberNotFoundError,
    WorkspaceMemberPermissionError,
    WorkspaceOwnerModificationError,
    add_workspace_member,
    create_workspace,
    remove_workspace_member,
    update_workspace,
    update_workspace_member_role,
)

PASSWORD = "SecurePassword123!"


def create_test_user(db_session: Session, email: str) -> User:
    """Create a test user through the actual registration service."""
    hashed_password = hash_password(PASSWORD)
    user, _ = register_user(db_session, email, hashed_password)
    return user


def create_test_workspace(
    db_session: Session,
    owner_email: str,
    workspace_name: str = "Service Test Workspace",
) -> tuple[User, Workspace]:
    """Create a user and a separate workspace owned by that user."""
    owner = create_test_user(db_session, owner_email)
    # Registration creates a personal workspace. This test creates a
    # separate workspace so each test has an explicit workspace under test.
    workspace = create_workspace(
        db_session,
        name=workspace_name,
        owner=owner,
    )
    return owner, workspace


def add_test_member(
    db_session: Session,
    workspace_id: UUID,
    email: str,
    role: str = "member",
) -> tuple[User, WorkspaceMember]:
    """Create a user and directly add a membership for service-level tests."""
    user = create_test_user(db_session, email)
    membership = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user.id,
        role=role,
    )
    db_session.add(membership)
    db_session.commit()
    db_session.refresh(membership)
    return user, membership


def get_membership(
    db_session: Session,
    workspace_id: UUID,
    user_id: UUID,
) -> WorkspaceMember | None:
    """Return a user's membership in a workspace, if it exists."""
    return db_session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
def get_activity_events(
    db_session: Session,
    workspace_id: UUID,
    event_type: str | None = None,
) -> list[ActivityEvent]:
    """Return activity events for a workspace, optionally filtered by type."""
    statement = select(ActivityEvent).where(
        ActivityEvent.workspace_id == workspace_id,
    )

    if event_type is not None:
        statement = statement.where(
            ActivityEvent.event_type == event_type,
        )

    return list(
        db_session.scalars(statement.order_by(ActivityEvent.created_at))
    )

# ---------------------------------------------------------------------------
# Role update tests
# ---------------------------------------------------------------------------


def test_owner_can_promote_member_to_admin(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-promote@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-promote@example.com",
    )

    updated = update_workspace_member_role(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=member.id,
        new_role="admin",
    )

    assert updated.role == "admin"


def test_owner_can_demote_admin_to_member(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-demote@example.com",
    )
    admin, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-demote@example.com",
        role="admin",
    )

    updated = update_workspace_member_role(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=admin.id,
        new_role="member",
    )

    assert updated.role == "member"


def test_admin_cannot_change_member_role(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-admin-deny@example.com",
    )
    admin, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-role-deny@example.com",
        role="admin",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-role-deny@example.com",
    )

    with pytest.raises(WorkspaceMemberPermissionError):
        update_workspace_member_role(
            db_session,
            workspace_id=workspace.id,
            actor_id=admin.id,
            target_user_id=member.id,
            new_role="admin",
        )


def test_member_cannot_change_member_role(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-member-deny@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-role-actor@example.com",
    )
    target, _ = add_test_member(
        db_session,
        workspace.id,
        "member-role-target@example.com",
    )

    with pytest.raises(WorkspaceMemberPermissionError):
        update_workspace_member_role(
            db_session,
            workspace_id=workspace.id,
            actor_id=member.id,
            target_user_id=target.id,
            new_role="admin",
        )


def test_owner_cannot_change_own_role(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-self-role@example.com",
    )

    with pytest.raises(WorkspaceOwnerModificationError):
        update_workspace_member_role(
            db_session,
            workspace_id=workspace.id,
            actor_id=owner.id,
            target_user_id=owner.id,
            new_role="member",
        )


def test_invalid_role_is_rejected(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-invalid-role@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-invalid-role@example.com",
    )

    with pytest.raises(
        ValueError,
        match="Invalid workspace member role",
    ):
        update_workspace_member_role(
            db_session,
            workspace_id=workspace.id,
            actor_id=owner.id,
            target_user_id=member.id,
            new_role="owner",
        )


def test_role_update_rejects_missing_target(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-missing-target@example.com",
    )
    missing_user_id = UUID("00000000-0000-0000-0000-000000000001")

    with pytest.raises(WorkspaceMemberNotFoundError):
        update_workspace_member_role(
            db_session,
            workspace_id=workspace.id,
            actor_id=owner.id,
            target_user_id=missing_user_id,
            new_role="admin",
        )


# ---------------------------------------------------------------------------
# Member removal tests
# ---------------------------------------------------------------------------


def test_owner_can_remove_regular_member(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-remove-member@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-remove@example.com",
    )

    remove_workspace_member(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=member.id,
    )

    assert get_membership(db_session, workspace.id, member.id) is None


def test_owner_can_remove_admin(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-remove-admin@example.com",
    )
    admin, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-remove@example.com",
        role="admin",
    )

    remove_workspace_member(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=admin.id,
    )

    assert get_membership(db_session, workspace.id, admin.id) is None


def test_admin_can_remove_regular_member(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-admin-remove@example.com",
    )
    admin, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-remove-member@example.com",
        role="admin",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-removed-by-admin@example.com",
    )

    remove_workspace_member(
        db_session,
        workspace_id=workspace.id,
        actor_id=admin.id,
        target_user_id=member.id,
    )

    assert get_membership(db_session, workspace.id, member.id) is None


def test_admin_cannot_remove_another_admin(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-admin-deny-remove@example.com",
    )
    admin_one, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-one@example.com",
        role="admin",
    )
    admin_two, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-two@example.com",
        role="admin",
    )

    with pytest.raises(WorkspaceMemberPermissionError):
        remove_workspace_member(
            db_session,
            workspace_id=workspace.id,
            actor_id=admin_one.id,
            target_user_id=admin_two.id,
        )


def test_member_cannot_remove_another_member(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-member-deny-remove@example.com",
    )
    member_one, _ = add_test_member(
        db_session,
        workspace.id,
        "member-one@example.com",
    )
    member_two, _ = add_test_member(
        db_session,
        workspace.id,
        "member-two@example.com",
    )

    with pytest.raises(WorkspaceMemberPermissionError):
        remove_workspace_member(
            db_session,
            workspace_id=workspace.id,
            actor_id=member_one.id,
            target_user_id=member_two.id,
        )


def test_member_cannot_remove_self(db_session: Session) -> None:
    _, workspace = create_test_workspace(
        db_session,
        "owner-self-remove@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-self-remove@example.com",
    )

    with pytest.raises(WorkspaceMemberPermissionError):
        remove_workspace_member(
            db_session,
            workspace_id=workspace.id,
            actor_id=member.id,
            target_user_id=member.id,
        )


def test_workspace_owner_cannot_be_removed(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-protected-remove@example.com",
    )
    admin, _ = add_test_member(
        db_session,
        workspace.id,
        "admin-owner-remove@example.com",
    )

    admin_membership = get_membership(
        db_session,
        workspace.id,
        admin.id,
    )
    assert admin_membership is not None

    admin_membership.role = "admin"
    db_session.flush()

    with pytest.raises(WorkspaceOwnerModificationError):
        remove_workspace_member(
            db_session,
            workspace_id=workspace.id,
            actor_id=admin.id,
            target_user_id=owner.id,
        )

    owner_membership = get_membership(
        db_session,
        workspace.id,
        owner.id,
    )
    assert owner_membership is not None
    assert owner_membership.role == "owner"


def test_remove_missing_member_raises_error(db_session: Session) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-missing-remove@example.com",
    )
    missing_user_id = UUID("00000000-0000-0000-0000-000000000002")

    with pytest.raises(WorkspaceMemberNotFoundError):
        remove_workspace_member(
            db_session,
            workspace_id=workspace.id,
            actor_id=owner.id,
            target_user_id=missing_user_id,
        )


def test_role_update_rejects_missing_workspace(db_session: Session) -> None:
    owner = create_test_user(
        db_session,
        "owner-missing-workspace@example.com",
    )
    missing_workspace_id = UUID("00000000-0000-0000-0000-000000000003")

    with pytest.raises(WorkspaceMemberNotFoundError):
        update_workspace_member_role(
            db_session,
            workspace_id=missing_workspace_id,
            actor_id=owner.id,
            target_user_id=owner.id,
            new_role="admin",
        )


def test_remove_rejects_missing_workspace(db_session: Session) -> None:
    owner = create_test_user(
        db_session,
        "owner-missing-remove-workspace@example.com",
    )
    missing_workspace_id = UUID("00000000-0000-0000-0000-000000000004")

    with pytest.raises(WorkspaceMemberNotFoundError):
        remove_workspace_member(
            db_session,
            workspace_id=missing_workspace_id,
            actor_id=owner.id,
            target_user_id=owner.id,
        )
# ---------------------------------------------------------------------------
# Workspace and member activity event tests
# ---------------------------------------------------------------------------


def test_workspace_update_records_activity_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-update@example.com",
    )

    updated = update_workspace(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        name="Updated Workspace Name",
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "workspace.updated",
    )

    assert updated.name == "Updated Workspace Name"
    assert len(events) == 1

    event = events[0]
    assert event.workspace_id == workspace.id
    assert event.actor_id == owner.id
    assert event.event_type == "workspace.updated"
    assert event.resource_type == "workspace"
    assert event.resource_id == workspace.id
    assert event.event_metadata == {
        "changed_fields": ["name"],
    }


def test_workspace_update_without_changes_records_no_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-noop@example.com",
    )

    update_workspace(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        name=workspace.name,
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "workspace.updated",
    )

    assert events == []


def test_adding_workspace_member_records_activity_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-add@example.com",
    )
    member = create_test_user(
        db_session,
        "member-activity-add@example.com",
    )

    membership = add_workspace_member(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        email=member.email,
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "member.added",
    )

    assert membership.user_id == member.id
    assert membership.workspace_id == workspace.id
    assert len(events) == 1

    event = events[0]
    assert event.workspace_id == workspace.id
    assert event.actor_id == owner.id
    assert event.event_type == "member.added"
    assert event.resource_type == "member"
    assert event.resource_id == member.id
    assert event.event_metadata == {}


def test_member_role_change_records_activity_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-role@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-activity-role@example.com",
    )

    updated = update_workspace_member_role(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=member.id,
        new_role="admin",
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "member.role_changed",
    )

    assert updated.role == "admin"
    assert len(events) == 1

    event = events[0]
    assert event.workspace_id == workspace.id
    assert event.actor_id == owner.id
    assert event.event_type == "member.role_changed"
    assert event.resource_type == "member"
    assert event.resource_id == member.id
    assert event.event_metadata == {
        "old_role": "member",
        "new_role": "admin",
    }


def test_unchanged_member_role_records_no_activity_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-role-noop@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-activity-role-noop@example.com",
    )

    updated = update_workspace_member_role(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=member.id,
        new_role="member",
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "member.role_changed",
    )

    assert updated.role == "member"
    assert events == []


def test_removing_workspace_member_records_activity_event(
    db_session: Session,
) -> None:
    owner, workspace = create_test_workspace(
        db_session,
        "owner-activity-remove@example.com",
    )
    member, _ = add_test_member(
        db_session,
        workspace.id,
        "member-activity-remove@example.com",
    )

    remove_workspace_member(
        db_session,
        workspace_id=workspace.id,
        actor_id=owner.id,
        target_user_id=member.id,
    )

    events = get_activity_events(
        db_session,
        workspace.id,
        "member.removed",
    )

    assert get_membership(db_session, workspace.id, member.id) is None
    assert len(events) == 1

    event = events[0]
    assert event.workspace_id == workspace.id
    assert event.actor_id == owner.id
    assert event.event_type == "member.removed"
    assert event.resource_type == "member"
    assert event.resource_id == member.id
    assert event.event_metadata == {}