"""AES-256-GCM for contact details at rest. Stored as nonce (12 bytes) + ciphertext."""

import base64
import hashlib
import hmac
import os
from functools import lru_cache

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

_AAD = b"rise20.user_contact.v1"


@lru_cache
def _cipher() -> AESGCM:
    key = base64.b64decode(get_settings().contact_encryption_key)
    if len(key) != 32:
        raise ValueError("RISE20_CONTACT_ENCRYPTION_KEY must be base64 of exactly 32 bytes")
    return AESGCM(key)


def encrypt(value: str | None) -> bytes | None:
    if value is None:
        return None
    nonce = os.urandom(12)
    return nonce + _cipher().encrypt(nonce, value.encode("utf-8"), _AAD)


def decrypt(blob: bytes | None) -> str | None:
    if blob is None:
        return None
    return _cipher().decrypt(blob[:12], blob[12:], _AAD).decode("utf-8")


def lookup_hash(value: str, purpose: str) -> bytes:
    """A keyed hash for finding a value without storing it (HMAC-SHA256)."""
    key = base64.b64decode(get_settings().contact_encryption_key)
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).digest()
