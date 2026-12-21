"""add workspace activity events

Revision ID: 4f2467d22447
Revises: 0ea1c92c424c
Create Date: 2026-12-19 12:18:48.208979

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Revision identifiers used by Alembic.
revision: str = "4f2467d22447"
down_revision: str | Sequence[str] | None = "0ea1c92c424c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the workspace activity events table."""
    op.create_table(
        "activity_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=50), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "event_type IN ("
            "'project.created', "
            "'project.updated', "
            "'project.archived', "
            "'task.created', "
            "'task.updated', "
            "'task.deleted', "
            "'document.uploaded', "
            "'document.deleted', "
            "'workspace.updated', "
            "'member.added', "
            "'member.role_changed', "
            "'member.removed'"
            ")",
            name="ck_activity_events_event_type",
        ),
        sa.CheckConstraint(
            "resource_type IN ("
            "'project', "
            "'task', "
            "'document', "
            "'workspace', "
            "'member'"
            ")",
            name="ck_activity_events_resource_type",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_activity_events_workspace_created",
        "activity_events",
        ["workspace_id", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the workspace activity events table."""
    op.drop_index(
        "ix_activity_events_workspace_created",
        table_name="activity_events",
    )
    op.drop_table("activity_events")
