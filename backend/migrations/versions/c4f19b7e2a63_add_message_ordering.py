
"""Add database-generated message ordering."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4f19b7e2a63"
down_revision: str | Sequence[str] | None = "8942e483a1bc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add a stable database-generated ordering key to messages."""

    op.add_column(
        "messages",
        sa.Column(
            "message_number",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
    )

    op.create_unique_constraint(
        "uq_messages_message_number",
        "messages",
        ["message_number"],
    )

    op.drop_index(
        "ix_messages_conversation_created",
        table_name="messages",
    )

    op.create_index(
        "ix_messages_conversation_number",
        "messages",
        ["conversation_id", "message_number"],
        unique=False,
    )


def downgrade() -> None:
    """Restore the previous message ordering schema."""

    op.drop_index(
        "ix_messages_conversation_number",
        table_name="messages",
    )

    op.drop_constraint(
        "uq_messages_message_number",
        "messages",
        type_="unique",
    )

    op.drop_column("messages", "message_number")

    op.create_index(
        "ix_messages_conversation_created",
        "messages",
        ["conversation_id", "created_at", "id"],
        unique=False,
    )
