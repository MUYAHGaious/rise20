"""In-app notifications and the email queue (PRD §14).

`notify` writes the notification and, if the member wants that kind by email,
a queued email in the same transaction. A background loop in the API process
sends queued emails and retries failures; administrators see each delivery's
status.
"""

import logging
import uuid
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import EmailDelivery, Notification, NotificationPreference, User
from app.mail import templates
from app.mail.sender import Mailer
from app.modules.common import render
from app.security.sessions import now

log = logging.getLogger(__name__)

# Which email preference governs each event type: (preference key, sent by default, can be turned off).
EMAIL_RULES: Final[dict[str, tuple[str, bool, bool]]] = {
    "security.new_sign_in": ("security.new_sign_in", True, False),
    "account.status": ("account.status", True, False),
    "review.confirmed": ("review.decided", True, True),
    "review.declined": ("review.decided", True, True),
    "group.assigned": ("group.assigned", True, True),
    "group.vacated": ("group.assigned", True, True),
    "level.updated": ("level.updated", True, True),
    "moderation.outcome": ("moderation.outcome", True, True),
    "report.outcome": ("moderation.outcome", True, True),
    "announcement": ("announcement", True, True),
    "gift.pending": ("gift.pending", True, True),
    "gift.confirmed": ("gift.confirmed", True, True),
    "board.completed": ("board.completed", True, True),
    "board.upgrade_offer": ("level.updated", True, True),
    "board.auto_joined": ("level.updated", True, True),
    "account.system_owned": ("account.status", True, False),
}
MAX_ATTEMPTS: Final = 5


def _wants_email(db: Session, user_id: uuid.UUID, event_type: str) -> bool:
    rule = EMAIL_RULES.get(event_type)
    if rule is None:
        return False
    key, default, can_disable = rule
    if not can_disable:
        return True
    pref = db.get(NotificationPreference, (user_id, key))
    return pref.email_enabled if pref else default


def notify(
    db: Session,
    user_id: uuid.UUID,
    event_type: str,
    *,
    email: bool = True,
    announcement_id: uuid.UUID | None = None,
    **params: str,
) -> None:
    """Add an in-app notification, and queue an email if the member wants this kind."""
    note = Notification(id=uuid.uuid4(), user_id=user_id, event_type=event_type, params=params)
    db.add(note)
    if email and _wants_email(db, user_id, event_type):
        db.flush()
        db.add(
            EmailDelivery(
                user_id=user_id,
                template=event_type,
                notification_id=note.id,
                announcement_id=announcement_id,
            )
        )


def process_email_queue(db: Session, mailer: Mailer, *, limit: int = 50) -> int:
    """Send queued emails. Returns how many were sent. Safe to run from several processes."""
    rows = list(
        db.execute(
            select(EmailDelivery)
            .where(EmailDelivery.status == "queued", EmailDelivery.attempts < MAX_ATTEMPTS)
            .order_by(EmailDelivery.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    sent = 0
    origin = get_settings().public_origin
    for delivery in rows:
        user = db.get(User, delivery.user_id) if delivery.user_id else None
        note = db.get(Notification, delivery.notification_id) if delivery.notification_id else None
        if user is None or note is None or user.account_status == "closed":
            delivery.status = "failed"
            delivery.last_error = "Recipient or notification no longer exists."
            continue
        title, body = render(note.event_type, {k: str(v) for k, v in note.params.items()})
        delivery.attempts += 1
        try:
            mailer.send(
                templates.notification(
                    user.email, user.display_name, title, body, f"{origin}/notifications"
                )
            )
        except Exception as exc:
            delivery.last_error = str(exc)[:500]
            if delivery.attempts >= MAX_ATTEMPTS:
                delivery.status = "failed"
            log.warning("email delivery %s failed: %s", delivery.id, exc)
            continue
        delivery.status = "sent"
        delivery.sent_at = now()
        sent += 1
    db.commit()
    return sent
