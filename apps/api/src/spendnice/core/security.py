"""Password hashing and random tokens."""

import asyncio
import hashlib
import secrets
from dataclasses import dataclass
from functools import lru_cache

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

_TOKEN_BYTES = 32
# Each hash uses 64 MiB for tens of milliseconds, so a burst of sign-ins must queue.
_hash_slots = asyncio.Semaphore(4)
_passwords = PasswordHash((Argon2Hasher(),))


@dataclass(frozen=True, slots=True)
class PasswordCheck:
    is_correct: bool
    # Set when the stored hash uses old parameters and should be replaced.
    new_hash: str | None = None


async def hash_password(password: str) -> str:
    """Hash with argon2id, off the event loop."""
    async with _hash_slots:
        return await asyncio.to_thread(_passwords.hash, password)


async def check_password(password: str, stored_hash: str | None) -> PasswordCheck:
    """Compare a password with a hash.

    With no hash it does the same work and fails, so timing does not reveal unknown emails.
    """
    async with _hash_slots:
        is_match, new_hash = await asyncio.to_thread(
            lambda: _passwords.verify_and_update(password, stored_hash or _dummy_hash())
        )
    if stored_hash is None or not is_match:
        return PasswordCheck(is_correct=False)
    return PasswordCheck(is_correct=True, new_hash=new_hash)


@lru_cache
def _dummy_hash() -> str:
    return _passwords.hash(secrets.token_urlsafe())


def new_token() -> str:
    """Return a random token for a cookie or an emailed link."""
    return secrets.token_urlsafe(_TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Hash a token for storage. It is random, so a fast hash is enough."""
    return hashlib.sha256(token.encode()).hexdigest()
