
"""Add document processing leases."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "094cd2cbbf4d"
down_revision: str | Sequence[str] | None = "94bdab75a51c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add document processing lease and ownership columns."""

    op.add_column(
        "documents",
        sa.Column(
            "processing_lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "processing_token",
            sa.Uuid(),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Remove document processing lease and ownership columns."""

    op.drop_column("documents", "processing_token")
    op.drop_column("documents", "processing_lease_expires_at")
