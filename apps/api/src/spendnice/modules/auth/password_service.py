"""Changing a password while signed in."""

import uuid
from datetime import timedelta

from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.breached_passwords import BreachedPasswords, refuse_breached_password
from spendnice.core.dates import utc_now
from spendnice.core.errors import FieldMessage, UnauthorizedError, ValidationError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import check_password, hash_password, hash_token, new_token
from spendnice.core.tasks import TaskQueue
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.domain.session_rules import is_remembered
from spendnice.modules.auth.models import TokenPurpose
from spendnice.modules.auth.schemas import ChangePasswordRequest, SignedInUser
from spendnice.modules.auth.tasks import SendEmailArgs, send_email

CHANGE_PER_USER = Limit("change_password.user", max_hits=5, window_seconds=15 * 60)


async def require_current_password(
    session: AsyncSession, user_id: uuid.UUID, password: SecretStr
) -> str | None:
    """Raise a field error unless this is the user's password. Returns the stored hash."""
    async with session.begin():
        user = await repository.find_user(session, user_id)
    stored_hash = user.password_hash if user else None
    check = await check_password(password.get_secret_value(), stored_hash)
    if not check.is_correct:
        raise ValidationError(
            "wrong current password", field_errors={"current_password": FieldMessage.PASSWORD_WRONG}
        )
    return stored_hash


async def change_password(
    session: AsyncSession,
    current_user: SignedInUser,
    request: ChangePasswordRequest,
    *,
    session_token: str,
    limiter: RateLimiter,
    breached_passwords: BreachedPasswords,
    queue: TaskQueue,
    client: ClientInfo,
) -> tuple[str, timedelta | None]:
    """Change the password and end every other session.

    This session continues under a new token, in case the old one was stolen. Returns the
    token, and how long the cookie lasts or None if it ends with the browser.
    """
    await limiter.hit(CHANGE_PER_USER, str(current_user.id))
    stored_hash = await require_current_password(session, current_user.id, request.current_password)
    await refuse_breached_password(breached_passwords, request.new_password, field="new_password")
    password_hash = await hash_password(request.new_password.get_secret_value())

    token = new_token()
    async with session.begin():
        user = await repository.lock_user(session, current_user.id)
        found = await repository.find_session(session, hash_token(session_token))
        # Another request may have changed the password or signed out while we were hashing.
        if user is None or found is None or user.password_hash != stored_hash:
            raise UnauthorizedError("account changed during the request")
        row, now = found[0], utc_now()
        expires_at = row.expires_at
        keep_signed_in = is_remembered(row.created_at, expires_at)
        user.password_hash = password_hash
        user.password_changed_at = now
        # As a reset does: a password is changed to shut others out.
        user.google_sub = None
        await repository.delete_sessions(session, user.id, keep=row.id)
        if not await repository.rotate_session(
            session, user.id, row.id, token_hash=hash_token(token), now=now
        ):
            raise UnauthorizedError("signed out during the request")
        await repository.void_tokens(
            session, user.id, [TokenPurpose.RESET_PASSWORD, TokenPurpose.CHANGE_EMAIL], now=now
        )
        # Its link is void, so the change it was waiting for cannot happen.
        user.pending_email = None
        record_audit_event(session, "auth.password_changed", client=client, user_id=user.id)
        await notify_user_changed(session, user.id)
    await queue.defer(send_email, SendEmailArgs(kind=EmailKind.PASSWORD_CHANGED, user_id=user.id))
    return token, expires_at - now if keep_signed_in else None
