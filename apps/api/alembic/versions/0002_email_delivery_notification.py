"""email delivery points at the notification it sends

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("email_delivery", sa.Column("notification_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_email_delivery_notification_id_notification"),
        "email_delivery",
        "notification",
        ["notification_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        op.f("ix_email_delivery_notification_id"), "email_delivery", ["notification_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_email_delivery_notification_id"), table_name="email_delivery")
    op.drop_constraint(
        op.f("fk_email_delivery_notification_id_notification"), "email_delivery", type_="foreignkey"
    )
    op.drop_column("email_delivery", "notification_id")
