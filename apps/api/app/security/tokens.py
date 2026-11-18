"""Random tokens for sessions, email links and invitations. Only their SHA-256 is stored."""

import hashlib
import secrets


def new_token() -> tuple[str, bytes]:
    """A 256-bit URL-safe token and the hash to store."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> bytes:
    return hashlib.sha256(raw.encode("utf-8")).digest()
