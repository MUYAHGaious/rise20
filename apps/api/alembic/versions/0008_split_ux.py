"""split display snapshots and Legend upgrade accept/decline offers

Revision ID: 0008
Revises: 0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.roles import APP_ROLE

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "community_group",
        sa.Column("left_split_snapshot", postgresql.JSONB(), nullable=True),
    )
    op.add_column(
        "community_group",
        sa.Column("right_split_snapshot", postgresql.JSONB(), nullable=True),
    )
    op.create_table(
        "board_upgrade_offer",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("from_group_id", sa.Uuid(), nullable=False),
        sa.Column("target_group_id", sa.Uuid(), nullable=False),
        sa.Column("target_level_id", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(length=10), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'declined')",
            name=op.f("ck_board_upgrade_offer_status"),
        ),
        sa.ForeignKeyConstraint(
            ["from_group_id"],
            ["community_group.id"],
            name=op.f("fk_board_upgrade_offer_from_group_id_community_group"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_group_id"],
            ["community_group.id"],
            name=op.f("fk_board_upgrade_offer_target_group_id_community_group"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_level_id"],
            ["community_level.id"],
            name=op.f("fk_board_upgrade_offer_target_level_id_community_level"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_board_upgrade_offer_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_board_upgrade_offer")),
    )
    op.create_index(op.f("ix_board_upgrade_offer_user_id"), "board_upgrade_offer", ["user_id"])
    op.create_index(
        op.f("ix_board_upgrade_offer_from_group_id"), "board_upgrade_offer", ["from_group_id"]
    )
    op.create_index(
        op.f("ix_board_upgrade_offer_target_group_id"), "board_upgrade_offer", ["target_group_id"]
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON board_upgrade_offer TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_index(op.f("ix_board_upgrade_offer_target_group_id"), table_name="board_upgrade_offer")
    op.drop_index(op.f("ix_board_upgrade_offer_from_group_id"), table_name="board_upgrade_offer")
    op.drop_index(op.f("ix_board_upgrade_offer_user_id"), table_name="board_upgrade_offer")
    op.drop_table("board_upgrade_offer")
    op.drop_column("community_group", "right_split_snapshot")
    op.drop_column("community_group", "left_split_snapshot")
