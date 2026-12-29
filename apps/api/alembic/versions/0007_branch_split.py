"""track independent left and right branch splits on community_group

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "community_group",
        sa.Column("left_split_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "community_group",
        sa.Column("right_split_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("community_group", "right_split_at")
    op.drop_column("community_group", "left_split_at")
