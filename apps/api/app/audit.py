"""Writing to the append-only audit log. The database fills seq, created_at and the hash chain."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record(
    db: Session,
    *,
    actor: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str | uuid.UUID | None = None,
    reason: str | None = None,
    approver: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Add an audit row in the current transaction. Holds IDs only, never names or contact details."""
    db.add(
        AuditLog(
            actor_user_id=actor,
            approver_user_id=approver,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            reason=reason,
            metadata_=metadata or {},
        )
    )
