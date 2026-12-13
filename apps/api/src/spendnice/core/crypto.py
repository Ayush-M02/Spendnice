"""AES-256-GCM for short-lived secrets, and keyed hashing for identifiers we must not store."""

import hashlib
import hmac
import os
from base64 import b64decode, b64encode
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_BYTES = 32
_NONCE_BYTES = 12


class DecryptionError(Exception):
    """The ciphertext is malformed, was tampered with, or uses a retired key."""


class KeyRing:
    """Encrypts with the first key and decrypts with any, so keys can be rotated."""

    def __init__(self, keys: Mapping[str, bytes]) -> None:
        if not keys:
            raise ValueError("at least one encryption key is required")
        for key_id, key in keys.items():
            if not key_id or "." in key_id:
                raise ValueError("key ids must be non-empty and contain no dots")
            if len(key) != KEY_BYTES:
                raise ValueError(f"encryption keys must be {KEY_BYTES} bytes")
        self._ciphers = {key_id: AESGCM(key) for key_id, key in keys.items()}
        self._current_id = next(iter(keys))

    def encrypt(self, plaintext: str, *, context: str) -> str:
        """Encrypt, binding the result to `context` (e.g. an import id) so it cannot be reused."""
        nonce = os.urandom(_NONCE_BYTES)
        sealed = self._ciphers[self._current_id].encrypt(
            nonce, plaintext.encode(), self._associated_data(self._current_id, context)
        )
        return f"{self._current_id}.{b64encode(nonce + sealed).decode()}"

    def decrypt(self, token: str, *, context: str) -> str:
        """Decrypt a value produced by `encrypt` with the same context."""
        key_id, _, body = token.partition(".")
        cipher = self._ciphers.get(key_id)
        if cipher is None:
            raise DecryptionError("unknown key id")
        try:
            raw = b64decode(body, validate=True)
            plaintext = cipher.decrypt(
                raw[:_NONCE_BYTES], raw[_NONCE_BYTES:], self._associated_data(key_id, context)
            )
        except (InvalidTag, ValueError) as exc:
            raise DecryptionError("ciphertext rejected") from exc
        return plaintext.decode()

    @staticmethod
    def _associated_data(key_id: str, context: str) -> bytes:
        return f"{key_id}:{context}".encode()


def keyed_hash(key: bytes, value: str) -> str:
    """HMAC-SHA256 a value (IP address, email) so it can be matched but not read back."""
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
