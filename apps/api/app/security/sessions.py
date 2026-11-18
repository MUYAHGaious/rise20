"""Server-side sessions. The browser holds a random token in an HttpOnly cookie; the database holds its hash."""

import ipaddress
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Final

from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import User, UserSession
from app.db.session import get_db
from app.errors import ApiError
from app.security.tokens import hash_token, new_token

COOKIE_NAME: Final = "__Host-rise20_session"
_TOUCH_EVERY: Final = timedelta(minutes=5)
STAFF: Final = ("moderator", "administrator", "super_administrator")
ADMINS: Final = ("administrator", "super_administrator")


@dataclass(frozen=True)
class Current:
    user: User
    session: UserSession


def now() -> datetime:
    return datetime.now(UTC)


def start_session(
    db: Session,
    user: User,
    request: Request,
    response: Response,
    *,
    device_hash: bytes | None = None,
) -> None:
    """Create a session for `user` and set its cookie. A fresh token every sign-in."""
    raw, token_hash = new_token()
    expires = now() + timedelta(days=get_settings().session_days)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires,
            ip_address=_ip_for_storage(request),
            device_hash=device_hash,
            user_agent=(request.headers.get("user-agent") or "")[:300] or None,
        )
    )
    response.set_cookie(
        COOKIE_NAME,
        raw,
        max_age=int(timedelta(days=get_settings().session_days).total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def _ip_for_storage(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else None)
    )
    if not ip:
        return None
    try:
        return str(ipaddress.ip_address(ip))
    except ValueError:
        return None


def clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", secure=True, httponly=True, samesite="lax")


def _token_from(request: Request) -> str | None:
    cookie = request.cookies.get(COOKIE_NAME)
    if cookie:
        return cookie
    auth = request.headers.get("authorization", "")
    # A future mobile app sends the same opaque token as a bearer token.
    return auth[7:].strip() or None if auth.lower().startswith("bearer ") else None


def resolve(db: Session, request: Request) -> Current | None:
    raw = _token_from(request)
    if not raw:
        return None
    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == hash_token(raw), UserSession.revoked_at.is_(None))
    ).first()
    if row is None:
        return None
    session, user = row
    if session.expires_at <= now() or user.account_status in ("suspended", "closed"):
        return None
    if now() - session.last_seen_at > _TOUCH_EVERY:
        session.last_seen_at = now()
        db.commit()
    return Current(user=user, session=session)


def current_member(request: Request, db: Annotated[Session, Depends(get_db)]) -> Current:
    found = resolve(db, request)
    if found is None:
        raise ApiError(401, "Sign in to continue.")
    if found.user.account_status != "active":
        raise ApiError(403, "Confirm your email address first.", code="email_not_verified")
    return found


def current_staff(current: Annotated[Current, Depends(current_member)]) -> Current:
    if current.user.role not in STAFF:
        raise ApiError(403, "This needs a moderator or administrator.")
    return current


def current_admin(current: Annotated[Current, Depends(current_member)]) -> Current:
    if current.user.role not in ADMINS:
        raise ApiError(403, "This needs an administrator.")
    return current


def current_super_admin(current: Annotated[Current, Depends(current_member)]) -> Current:
    if current.user.role != "super_administrator":
        raise ApiError(403, "This needs a super administrator.")
    return current


def revoke_all(db: Session, user_id: uuid.UUID, *, except_session: uuid.UUID | None = None) -> None:
    stmt = update(UserSession).where(
        UserSession.user_id == user_id, UserSession.revoked_at.is_(None)
    )
    if except_session is not None:
        stmt = stmt.where(UserSession.id != except_session)
    db.execute(stmt.values(revoked_at=now()))


Member = Annotated[Current, Depends(current_member)]
Staff = Annotated[Current, Depends(current_staff)]
Admin = Annotated[Current, Depends(current_admin)]
SuperAdmin = Annotated[Current, Depends(current_super_admin)]
Db = Annotated[Session, Depends(get_db)]
