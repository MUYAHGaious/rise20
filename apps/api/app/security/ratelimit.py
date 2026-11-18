"""Fixed-window rate limits stored in PostgreSQL (no extra service needed)."""

import ipaddress
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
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
    """Count an attempt and raise 429 when over the limit. Call before any other change in the
    request: the count is committed straight away, so a later failure cannot undo it."""
    allowed = hit(db, key, limit=limit, window=window)
    db.commit()
    if not allowed:
        raise ApiError(429, "Too many attempts. Wait a few minutes and try again.")


def _trusted(peer: str, proxies: list[str]) -> bool:
    for entry in proxies:
        if peer == entry:
            return True
        try:
            if ipaddress.ip_address(peer) in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            continue
    return False


def client_ip(forwarded_for: str | None, peer: str | None) -> str:
    """The caller's address. X-Forwarded-For is believed only when the direct peer is a trusted
    proxy (Caddy), and then the right-most address not belonging to a proxy is used.
    IPv6 addresses are grouped by /64 so one device cannot rotate around a limit."""
    proxies = get_settings().trusted_proxies
    ip = peer or "unknown"
    if forwarded_for and peer and _trusted(peer, proxies):
        for raw in reversed(forwarded_for.split(",")):
            hop = raw.strip()
            try:
                ipaddress.ip_address(hop)
            except ValueError:
                break  # not an address: keep the last good one
            ip = hop
            if not _trusted(hop, proxies):
                break
    if ":" in ip:
        return ":".join(ip.split(":")[:4]) + "::/64"
    return ip
