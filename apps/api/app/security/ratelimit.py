"""Fixed-window rate limits stored in PostgreSQL (no extra service needed)."""

from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import ApiError


def hit(db: Session, key: str, *, limit: int, window: timedelta) -> bool:
    """Count one attempt for `key`. True while the count is within `limit` for the current window."""
    hits = db.execute(
        text(
            """
            INSERT INTO rate_limit (key, hits, window_started_at) VALUES (:key, 1, now())
            ON CONFLICT (key) DO UPDATE SET
              hits = CASE WHEN rate_limit.window_started_at < now() - make_interval(secs => :secs)
                          THEN 1 ELSE rate_limit.hits + 1 END,
              window_started_at = CASE WHEN rate_limit.window_started_at < now() - make_interval(secs => :secs)
                          THEN now() ELSE rate_limit.window_started_at END
            RETURNING hits
            """
        ),
        {"key": key[:200], "secs": window.total_seconds()},
    ).scalar_one()
    return hits <= limit


def enforce(db: Session, key: str, *, limit: int, window: timedelta) -> None:
    """Raise 429 when over the limit. The count is committed even though the request then fails."""
    if not hit(db, key, limit=limit, window=window):
        db.commit()
        raise ApiError(429, "Too many attempts. Wait a few minutes and try again.")


def client_ip(forwarded_for: str | None, peer: str | None) -> str:
    """The caller's address. Caddy sets X-Forwarded-For; its first entry is the client.
    IPv6 addresses are grouped by /64 so one device cannot rotate around a limit."""
    ip = (forwarded_for.split(",")[0].strip() if forwarded_for else None) or peer or "unknown"
    if ":" in ip:
        return ":".join(ip.split(":")[:4]) + "::/64"
    return ip
