"""allow a member to hold seats on multiple boards (one seat per board)

Revision ID: 0009
Revises: 0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("uq_group_position_one_seat_per_member", table_name="group_position")
    op.create_index(
        "uq_group_position_one_seat_per_board",
        "group_position",
        ["group_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_group_position_one_seat_per_board", table_name="group_position")
    op.create_index(
        "uq_group_position_one_seat_per_member",
        "group_position",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
