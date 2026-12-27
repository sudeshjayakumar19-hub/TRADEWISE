from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Precomputed dummy Argon2id hash to equalize login timing for non-existent emails.
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("TradewiseDummyTimingGuard#2026!")


def hash_password(plain_password: str) -> str:
    """Hash a password with Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain password against an Argon2id hash."""
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Run Argon2id verification against a dummy hash to mitigate user-enumeration timing leaks."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if stored Argon2id parameters should be upgraded on next login."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe cryptographically secure random token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    """Return a SHA-256 hex digest of a raw token for safe database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(first: str, second: str) -> bool:
    """Compare two strings in constant time."""
    return hmac.compare_digest(first.encode("utf-8"), second.encode("utf-8"))


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently to lowercase trimmed form."""
    return email.strip().lower()


def utc_now() -> datetime:
    """Return the current UTC timezone-aware timestamp."""
    return datetime.now(UTC)


def validate_password_strength(password: str) -> str:
    """Enforce baseline password complexity rules."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if len(password) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    has_upper = any(ch.isupper() for ch in password)
    has_lower = any(ch.islower() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_upper and has_lower and has_digit):
        raise ValueError(
            "Password must include at least one uppercase letter, one lowercase letter, "
            "and one number."
        )
    return password
