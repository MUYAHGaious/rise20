"""Argon2id password hashing (OWASP: m=19 MiB, t=2, p=1)."""

from typing import Final

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_HASHER: Final = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)

# Verified against when the account does not exist, so a wrong email and a
# wrong password take the same time.
_DUMMY_HASH: Final = _HASHER.hash("rise20-timing-equaliser")

# The most common passwords of 12+ characters in public breach lists.
_BLOCKED: Final = frozenset(
    {
        "123456789012", "1234567890123", "12345678910", "qwertyuiop123", "password1234",
        "password12345", "passwordpassword", "iloveyou1234", "abcdefghijkl", "qwertyuiopas",
        "000000000000", "111111111111", "123123123123", "azertyuiop12", "motdepasse12",
    }
)  # fmt: skip


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """True if the password matches. Always does the full work, even with no account."""
    try:
        return _HASHER.verify(stored_hash or _DUMMY_HASH, password) and stored_hash is not None
    except VerifyMismatchError, VerificationError, InvalidHashError:
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _HASHER.check_needs_rehash(stored_hash)


def password_problem(password: str, *, username: str = "", email: str = "") -> str | None:
    """A reason to refuse this password, or None. No composition rules (NIST 800-63B)."""
    lowered = password.lower()
    if len(password) < 12:
        return "Use at least 12 characters."
    if lowered in _BLOCKED or len(set(password)) <= 2:
        return "This password is too common. Choose a less predictable one."
    if username and username.lower() in lowered:
        return "Don't include your username in your password."
    local = email.split("@", 1)[0].lower()
    if len(local) >= 4 and local in lowered:
        return "Don't include your email address in your password."
    return None
