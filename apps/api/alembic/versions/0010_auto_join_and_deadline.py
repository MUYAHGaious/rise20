"""add 24h upgrade deadline, auto-join preference, and system takeover timestamp

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "auto_join_next_board",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("system_owned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "board_upgrade_offer",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute("ALTER TABLE board_upgrade_offer DROP CONSTRAINT ck_board_upgrade_offer_status")
    op.execute(
        "ALTER TABLE board_upgrade_offer ADD CONSTRAINT ck_board_upgrade_offer_status "
        "CHECK (status IN ('pending', 'accepted', 'declined', 'expired'))"
    )
    # Backfill existing pending offers with a fresh 24-hour window.
    op.execute(
        "UPDATE board_upgrade_offer SET expires_at = now() + interval '24 hours' "
        "WHERE status = 'pending' AND expires_at IS NULL"
    )
    op.execute(
        "INSERT INTO app_config (key, value) VALUES ('timers.upgrade_join_hours', '24'::jsonb) "
        "ON CONFLICT (key) DO NOTHING"
    )


def downgrade() -> None:
    op.execute("DELETE FROM app_config WHERE key = 'timers.upgrade_join_hours'")
    op.execute("UPDATE board_upgrade_offer SET status = 'declined' WHERE status = 'expired'")
    op.execute("ALTER TABLE board_upgrade_offer DROP CONSTRAINT ck_board_upgrade_offer_status")
    op.execute(
        "ALTER TABLE board_upgrade_offer ADD CONSTRAINT ck_board_upgrade_offer_status "
        "CHECK (status IN ('pending', 'accepted', 'declined'))"
    )
    op.drop_column("board_upgrade_offer", "expires_at")
    op.drop_column("users", "system_owned_at")
    op.drop_column("users", "auto_join_next_board")
