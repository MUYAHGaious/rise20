"""upline relationship and completed board status

- users.upline_user_id: the member who invited this one (brief §3). Backfilled
  from invitations that were used.
- community_group gains the 'completed' status: a board that split at APEX is
  completed, not archived (brief §12).

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("upline_user_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_users_upline_user_id_users",
        "users",
        "users",
        ["upline_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_users_upline_user_id", "users", ["upline_user_id"])
    # A member's upline is the inviter of the invitation they used to join.
    op.execute(
        """
        UPDATE users u
        SET upline_user_id = i.inviter_user_id
        FROM invitation i
        WHERE i.used_by_user_id = u.id
          AND i.used_at IS NOT NULL
          AND i.inviter_user_id <> u.id
        """
    )
    op.execute("ALTER TABLE community_group DROP CONSTRAINT ck_community_group_status")
    op.execute(
        "ALTER TABLE community_group ADD CONSTRAINT ck_community_group_status "
        "CHECK (status IN ('draft', 'active', 'archived', 'completed'))"
    )


def downgrade() -> None:
    op.execute("UPDATE community_group SET status = 'archived' WHERE status = 'completed'")
    op.execute("ALTER TABLE community_group DROP CONSTRAINT ck_community_group_status")
    op.execute(
        "ALTER TABLE community_group ADD CONSTRAINT ck_community_group_status "
        "CHECK (status IN ('draft', 'active', 'archived'))"
    )
    op.drop_index("ix_users_upline_user_id", table_name="users")
    op.drop_constraint("fk_users_upline_user_id_users", "users", type_="foreignkey")
    op.drop_column("users", "upline_user_id")
