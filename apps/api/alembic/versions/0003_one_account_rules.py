"""one account per phone number and per browser; invitation-only sign-up

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.roles import APP_ROLE

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A keyed hash of the phone number: lets the database refuse a second account with the
    # same number while the number itself stays encrypted.
    op.add_column("user_contact", sa.Column("phone_lookup", sa.LargeBinary(32), nullable=True))
    op.create_index(
        "uq_user_contact_phone_lookup",
        "user_contact",
        ["phone_lookup"],
        unique=True,
        postgresql_where=sa.text("phone_lookup IS NOT NULL"),
    )
    op.create_table(
        "signup_device",
        sa.Column("device_hash", sa.LargeBinary(32), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("released_by", sa.Uuid(), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_signup_device_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["released_by"],
            ["users.id"],
            name=op.f("fk_signup_device_released_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("device_hash", "user_id", name=op.f("pk_signup_device")),
    )
    op.create_index(op.f("ix_signup_device_user_id"), "signup_device", ["user_id"])
    op.add_column("user_session", sa.Column("device_hash", sa.LargeBinary(32), nullable=True))
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON signup_device TO {APP_ROLE}")
    config = sa.table(
        "app_config", sa.column("key", sa.String), sa.column("value", postgresql.JSONB)
    )
    op.bulk_insert(
        config,
        [
            {"key": "registration.invitation_only", "value": True},
            {"key": "registration.one_account_per_device", "value": True},
        ],
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM app_config WHERE key IN ('registration.invitation_only', 'registration.one_account_per_device')"
    )
    op.drop_column("user_session", "device_hash")
    op.drop_index(op.f("ix_signup_device_user_id"), table_name="signup_device")
    op.drop_table("signup_device")
    op.drop_index("uq_user_contact_phone_lookup", table_name="user_contact")
    op.drop_column("user_contact", "phone_lookup")
