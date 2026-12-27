from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class SecretDecryptionError(RuntimeError):
    """Raised when encrypted provider credentials cannot be decrypted or fail integrity checks."""


def _derive_fernet_key(app_secret: str) -> bytes:
    """Derive a deterministic 32-byte URL-safe base64 Fernet key scoped to provider tokens."""
    if not app_secret or len(app_secret) < 16:
        raise ValueError("APP_SECRET_KEY must be at least 16 characters for secret encryption.")
    digest = hashlib.sha256(f"tradewise-provider-token-v1:{app_secret}".encode()).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_secret(plaintext: str, *, app_secret: str) -> str:
    """Encrypt a sensitive backend credential or OAuth token using Fernet (AES-128-CBC + HMAC)."""
    if not plaintext:
        raise ValueError("Cannot encrypt an empty secret.")
    fernet = Fernet(_derive_fernet_key(app_secret))
    return fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str, *, app_secret: str) -> str:
    """Decrypt and verify integrity of a Fernet-encrypted credential or OAuth token."""
    if not ciphertext:
        raise SecretDecryptionError("Encrypted secret payload is empty.")
    fernet = Fernet(_derive_fernet_key(app_secret))
    try:
        return fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise SecretDecryptionError(
            "Failed to decrypt stored provider token (key mismatch or tampered ciphertext)."
        ) from exc
