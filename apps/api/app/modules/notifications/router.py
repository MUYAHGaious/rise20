"""The member's notifications (PRD §14)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import and_, func, or_, select, update

from app.db.models import Notification
from app.errors import ApiError
from app.modules.common import decode_cursor, encode_cursor, render
from app.schemas.chat import NotificationOut, NotificationPage
from app.schemas.common import CursorQuery
from app.security.sessions import Db, Member, now

router = APIRouter(prefix="/notifications", tags=["notifications"])


def to_out(n: Notification) -> NotificationOut:
    params = {k: str(v) for k, v in n.params.items()}
    title, body = render(n.event_type, params)
    return NotificationOut(
        id=n.id,
        event_type=n.event_type,
        title=title,
        body=body,
        params=params,
        read=n.read_at is not None,
        created_at=n.created_at,
    )


def unread_count(db: Db, user_id: uuid.UUID) -> int:
    return db.execute(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
    ).scalar_one()


@router.get("", response_model=NotificationPage, operation_id="listNotifications")
def list_notifications(
    current: Member, db: Db, q: Annotated[CursorQuery, Query()]
) -> NotificationPage:
    stmt = select(Notification).where(Notification.user_id == current.user.id)
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                Notification.created_at < after[0],
                and_(Notification.created_at == after[0], Notification.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return NotificationPage(
        items=[to_out(n) for n in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
        unread_count=unread_count(db, current.user.id),
    )


@router.patch(
    "/{notification_id}/read", response_model=NotificationOut, operation_id="markNotificationRead"
)
def mark_read(notification_id: uuid.UUID, current: Member, db: Db) -> NotificationOut:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != current.user.id:
        raise ApiError(404, "That notification wasn't found.")
    if n.read_at is None:
        n.read_at = now()
        db.commit()
    return to_out(n)


@router.post("/read-all", status_code=204, operation_id="markAllNotificationsRead")
def mark_all_read(current: Member, db: Db) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == current.user.id, Notification.read_at.is_(None))
        .values(read_at=now())
    )
    db.commit()
