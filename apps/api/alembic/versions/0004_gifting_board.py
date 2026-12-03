"""gifting board: gifts, confirmations, disputes and configurable timers

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.roles import APP_ROLE

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "gift",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("giver_user_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=10), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("disputed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disputed_by", sa.Uuid(), nullable=True),
        sa.Column("dispute_reason", sa.String(length=1000), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolution_note", sa.String(length=1000), nullable=True),
        sa.CheckConstraint("amount > 0", name=op.f("ck_gift_amount_positive")),
        sa.CheckConstraint("giver_user_id <> recipient_user_id", name=op.f("ck_gift_not_self")),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'disputed', 'resolved')",
            name=op.f("ck_gift_status"),
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["users.id"],
            name=op.f("fk_gift_confirmed_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["disputed_by"],
            ["users.id"],
            name=op.f("fk_gift_disputed_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["giver_user_id"],
            ["users.id"],
            name=op.f("fk_gift_giver_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["community_group.id"],
            name=op.f("fk_gift_group_id_community_group"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["users.id"],
            name=op.f("fk_gift_recipient_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["users.id"],
            name=op.f("fk_gift_resolved_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gift")),
    )
    op.create_index(op.f("ix_gift_group_id"), "gift", ["group_id"])
    op.create_index("ix_gift_group_status", "gift", ["group_id", "status"])
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON gift TO {APP_ROLE}")

    # Configurable time limits (gifting-board brief §8). Defaults: a Spark has 24 hours
    # to make their first gift, and a Legend has 1 hour to advance after the fourth gift.
    config = sa.table(
        "app_config", sa.column("key", sa.String), sa.column("value", postgresql.JSONB)
    )
    op.bulk_insert(
        config,
        [
            {"key": "timers.gift_payment_hours", "value": 24},
            {"key": "timers.advancement_hours", "value": 1},
            # Entry amount per level, in cents (gifting-board brief §6).
            {
                "key": "gifting.entry_amounts",
                "value": {
                    "GENESIS": 300,
                    "IGNITE": 1200,
                    "ASCEND": 4800,
                    "SUMMIT": 19200,
                    "APEX": 76800,
                },
            },
        ],
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM app_config WHERE key IN ('timers.gift_payment_hours', 'timers.advancement_hours', 'gifting.entry_amounts')"
    )
    op.drop_index("ix_gift_group_status", table_name="gift")
    op.drop_index(op.f("ix_gift_group_id"), table_name="gift")
    op.drop_table("gift")
