"""Use cases for accounts and sessions."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.crypto import keyed_hash
from spendnice.core.dates import utc_now
from spendnice.core.db import SessionFactory
from spendnice.core.errors import ErrorCode, RateLimitError, UnauthorizedError
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import check_password, hash_token, new_token
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain.session_rules import (
    SessionTimes,
    is_session_valid,
    needs_touch,
    session_lifetime,
)
from spendnice.modules.auth.models import UserSession
from spendnice.modules.auth.schemas import SignedInUser, SignInRequest

SIGN_IN_PER_EMAIL = Limit("sign_in.email", max_hits=5, window_seconds=15 * 60)


async def create_user(
    session: AsyncSession, *, email: str, password_hash: str, client: ClientInfo
) -> uuid.UUID | None:
    """Add an account in the caller's transaction, or return None if the email has one."""
    user_id = await repository.insert_user(
        session, email=email, password_hash=password_hash, now=utc_now()
    )
    event = "auth.sign_up" if user_id else "auth.sign_up_email_taken"
    record_audit_event(session, event, client=client, user_id=user_id)
    return user_id


async def sign_in(
    session: AsyncSession,
    request: SignInRequest,
    *,
    limiter: RateLimiter,
    hash_key: bytes,
    client: ClientInfo,
    replaced_token: str | None,
) -> tuple[str, timedelta]:
    """Check the password and start a session. Returns its token and lifetime.

    Uses several short transactions: hashing is slow, and a failure must be saved even
    though the request is refused.
    """
    await limiter.hit(SIGN_IN_PER_EMAIL, request.email)
    email_hash = keyed_hash(hash_key, f"sign_in:{request.email}")
    async with session.begin():
        locked_until = await repository.find_lock(session, email_hash, now=utc_now())
        user = await repository.find_user_by_email(session, request.email)
    if locked_until is not None:
        wait = locked_until - utc_now()
        # Same answer as the rate limit, whether or not the email has an account.
        raise RateLimitError("sign-in locked", retry_after=max(1, round(wait.total_seconds())))

    stored_hash = user.password_hash if user else None
    check = await check_password(request.password.get_secret_value(), stored_hash)
    if user is None or not check.is_correct:
        await _record_failure(session, email_hash, client=client, user_id=user.id if user else None)
        raise _bad_credentials()

    now = utc_now()
    token, lifetime = new_token(), session_lifetime(keep_signed_in=request.keep_signed_in)
    async with session.begin():
        latest = await repository.lock_user(session, user.id)
        # The password may have changed, or the account gone, while we were hashing.
        if latest is None or latest.password_hash != stored_hash:
            raise _bad_credentials()
        if check.new_hash is not None:
            latest.password_hash = check.new_hash
        if replaced_token is not None:
            await repository.delete_session(session, hash_token(replaced_token))
        await repository.clear_failures(session, email_hash)
        session.add(
            UserSession(
                user_id=user.id,
                token_hash=hash_token(token),
                created_at=now,
                last_seen_at=now,
                expires_at=now + lifetime,
                ip_hash=client.ip_hash,
                user_agent=client.user_agent,
            )
        )
        record_audit_event(session, "auth.sign_in", client=client, user_id=user.id)
    return token, lifetime


async def _record_failure(
    session: AsyncSession, email_hash: str, *, client: ClientInfo, user_id: uuid.UUID | None
) -> None:
    async with session.begin():
        is_locked = await repository.record_failure(session, email_hash, now=utc_now())
        record_audit_event(session, "auth.sign_in_failed", client=client, user_id=user_id)
        if is_locked:
            record_audit_event(session, "auth.locked", client=client, user_id=user_id)


def _bad_credentials() -> UnauthorizedError:
    return UnauthorizedError("wrong email or password", code=ErrorCode.INVALID_CREDENTIALS)


async def authenticate(session: AsyncSession, token: str | None) -> SignedInUser:
    """Return the owner of a session token, or raise `UnauthorizedError`."""
    if token is None:
        raise UnauthorizedError("no session cookie")
    now = utc_now()
    async with session.begin():
        found = await repository.find_session(session, hash_token(token))
        if found is None:
            raise UnauthorizedError("unknown session")
        row, user = found
        times = SessionTimes(row.created_at, row.last_seen_at, row.expires_at)
        if not is_session_valid(times, password_changed_at=user.password_changed_at, now=now):
            raise UnauthorizedError("session no longer valid")
        if needs_touch(row.last_seen_at, now=now):
            await repository.touch_session(session, user.id, row.id, now=now)
    return SignedInUser(
        id=user.id, email=user.email, is_email_verified=user.email_verified_at is not None
    )


async def sign_out(session: AsyncSession, token: str | None, *, client: ClientInfo) -> None:
    """End the session if there is one."""
    if token is None:
        return
    async with session.begin():
        user_id = await repository.delete_session(session, hash_token(token))
        if user_id is not None:
            record_audit_event(session, "auth.sign_out", client=client, user_id=user_id)


async def purge_dead_rows(session_factory: SessionFactory, *, now: datetime) -> tuple[int, int]:
    """Delete finished sessions and forgotten sign-in failures. Returns how many of each."""
    async with session_factory() as session, session.begin():
        return (
            await repository.delete_dead_sessions(session, now=now),
            await repository.delete_old_attempts(session, now=now),
        )
