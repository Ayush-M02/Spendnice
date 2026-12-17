"""Check passwords against Have I Been Pwned without revealing them.

Only the first 5 characters of the SHA-1 hash leave this process. The reply lists every known
hash with that prefix, and the match happens here.
"""

import hashlib
from typing import Annotated

import httpx
from fastapi import Depends, Request
from pydantic import SecretStr

from spendnice.core.errors import FieldMessage, ValidationError
from spendnice.core.logging import get_logger

log = get_logger(__name__)

RANGE_URL = "https://api.pwnedpasswords.com/range/"
TIMEOUT_SECONDS = 2
_PREFIX_CHARS = 5


class BreachedPasswords:
    """Looks passwords up in known breaches."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def contains(self, password: str) -> bool:
        """Say whether a password is known to attackers. Says no if the service is down."""
        # The service is keyed by SHA-1. Nothing here relies on it being a strong hash.
        digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
        prefix, suffix = digest[:_PREFIX_CHARS], digest[_PREFIX_CHARS:]
        try:
            response = await self._client.get(
                RANGE_URL + prefix,
                # Pads replies to hide their size. Padding rows have a count of 0.
                headers={"Add-Padding": "true"},
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            # People must still be able to sign up (SECURITY.md §2).
            log.warning("breach_check.unavailable", reason=type(exc).__name__)
            return False
        for line in response.text.splitlines():
            candidate, _, count = line.partition(":")
            if candidate == suffix:
                return count.strip() != "0"
        return False


async def refuse_breached_password(
    checker: BreachedPasswords, password: SecretStr, *, field: str
) -> None:
    """Raise `ValidationError` beside `field` if attackers already know the password."""
    if await checker.contains(password.get_secret_value()):
        raise ValidationError(
            "breached password", field_errors={field: FieldMessage.PASSWORD_BREACHED}
        )


def get_breached_passwords(request: Request) -> BreachedPasswords:
    """Return the process-wide checker."""
    checker: BreachedPasswords = request.app.state.breached_passwords
    return checker


BreachCheck = Annotated[BreachedPasswords, Depends(get_breached_passwords)]
