"""Use cases for accounts and sessions."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.crypto import keyed_hash
from spendnice.core.dates import utc_now
from spendnice.core.db import SessionFactory
from spendnice.core.errors import ErrorCode, RateLimitError, UnauthorizedError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import check_password, hash_token, new_token
from spendnice.core.tasks import TaskQueue
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.domain.session_rules import (
    SessionTimes,
    is_session_valid,
    needs_touch,
    session_lifetime,
)
from spendnice.modules.auth.models import User, UserSession
from spendnice.modules.auth.schemas import (
    AccountRecord,
    SessionRecord,
    SignedInUser,
    SignInRequest,
)
from spendnice.modules.auth.tasks import SendEmailArgs, send_email

SIGN_IN_PER_EMAIL = Limit("sign_in.email", max_hits=5, window_seconds=15 * 60)


@dataclass(frozen=True, slots=True)
class SignUpOutcome:
    user_id: uuid.UUID | None
    # False if the email already had an account, which `user_id` then names.
    is_new: bool


@dataclass(frozen=True, slots=True)
class Purged:
    sessions: int
    attempts: int
    links: int


def sign_in_attempts_key(hash_key: bytes, email: str) -> str:
    """Return the key under which failed sign-ins for an email are counted."""
    return keyed_hash(hash_key, f"sign_in:{email}")


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    password_hash: str | None,
    client: ClientInfo,
    google_sub: str | None = None,
) -> SignUpOutcome:
    """Add an account in the caller's transaction, unless the email has one.

    After committing, pass the result to `send_sign_up_email`, unless Google vouched for it.
    """
    user_id = await repository.insert_user(
        session, email=email, password_hash=password_hash, now=utc_now(), google_sub=google_sub
    )
    is_new = user_id is not None
    if not is_new:
        owner = await repository.find_user_by_email(session, email)
        user_id = owner.id if owner else None
    event = "auth.sign_up" if is_new else "auth.sign_up_email_taken"
    record_audit_event(session, event, client=client, user_id=user_id)
    return SignUpOutcome(user_id, is_new)


async def mark_email_verified(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Trust an email without a link, in the caller's transaction."""
    user = await repository.lock_user(session, user_id)
    if user is not None:
        user.email_verified_at = user.email_verified_at or utc_now()
        await notify_user_changed(session, user_id)


async def find_user_id(session: AsyncSession, email: str) -> uuid.UUID | None:
    """Return the id of the account with this email, in the caller's transaction."""
    user = await repository.find_user_by_email(session, email)
    return user.id if user else None


async def send_sign_up_email(queue: TaskQueue, outcome: SignUpOutcome) -> None:
    """Send a new user their verification link, or tell an existing one about the attempt."""
    kind = EmailKind.VERIFY_EMAIL if outcome.is_new else EmailKind.SIGN_UP_ATTEMPT
    await queue.defer(send_email, SendEmailArgs(kind=kind, user_id=outcome.user_id))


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
    email_hash = sign_in_attempts_key(hash_key, request.email)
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

    async with session.begin():
        latest = await repository.lock_user(session, user.id)
        # The password may have changed, or the account gone, while we were hashing.
        if latest is None or latest.password_hash != stored_hash:
            raise _bad_credentials()
        if check.new_hash is not None:
            latest.password_hash = check.new_hash
        await repository.clear_failures(session, email_hash)
        started = await start_session(
            session,
            user.id,
            keep_signed_in=request.keep_signed_in,
            client=client,
            replaced_token=replaced_token,
        )
        record_audit_event(session, "auth.sign_in", client=client, user_id=user.id)
    return started


async def start_session(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    keep_signed_in: bool,
    client: ClientInfo,
    replaced_token: str | None,
) -> tuple[str, timedelta]:
    """Add a session in the caller's transaction. Returns its token and lifetime."""
    now = utc_now()
    token, lifetime = new_token(), session_lifetime(keep_signed_in=keep_signed_in)
    # A new session id for every sign-in, so a planted cookie cannot be carried over.
    if replaced_token is not None:
        replaced_user = await repository.delete_session(session, hash_token(replaced_token))
        if replaced_user is not None:
            await notify_user_changed(session, replaced_user)
    session.add(
        UserSession(
            user_id=user_id,
            token_hash=hash_token(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + lifetime,
            ip_hash=client.ip_hash,
            user_agent=client.user_agent,
        )
    )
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
        found = await _find_valid_session(session, token, now=now)
        if found is None:
            raise UnauthorizedError("session unknown or no longer valid")
        row, user = found
        if needs_touch(row.last_seen_at, now=now):
            await repository.touch_session(session, user.id, row.id, now=now)
    return SignedInUser(
        id=user.id,
        email=user.email,
        is_email_verified=user.email_verified_at is not None,
        password_changed_at=user.password_changed_at if user.password_hash else None,
        pending_email=user.pending_email,
    )


async def find_session_owner(
    session_factory: SessionFactory, token: str | None
) -> uuid.UUID | None:
    """Return whose working session a token belongs to, without counting as activity."""
    if token is None:
        return None
    async with session_factory() as session, session.begin():
        found = await _find_valid_session(session, token, now=utc_now())
        return found[1].id if found else None


async def _find_valid_session(
    session: AsyncSession, token: str, *, now: datetime
) -> tuple[UserSession, User] | None:
    found = await repository.find_session(session, hash_token(token))
    if found is None:
        return None
    row, user = found
    times = SessionTimes(row.created_at, row.last_seen_at, row.expires_at)
    is_valid = is_session_valid(times, password_changed_at=user.password_changed_at, now=now)
    return found if is_valid else None


async def sign_out(session: AsyncSession, token: str | None, *, client: ClientInfo) -> None:
    """End the session if there is one."""
    if token is None:
        return
    async with session.begin():
        user_id = await repository.delete_session(session, hash_token(token))
        if user_id is not None:
            record_audit_event(session, "auth.sign_out", client=client, user_id=user_id)
            await notify_user_changed(session, user_id)


async def purge_dead_rows(session_factory: SessionFactory, *, now: datetime) -> Purged:
    """Delete finished sessions, forgotten sign-in failures and old links."""
    async with session_factory() as session, session.begin():
        return Purged(
            sessions=await repository.delete_dead_sessions(session, now=now),
            attempts=await repository.delete_old_attempts(session, now=now),
            links=await repository.delete_old_tokens(session, now=now),
        )


async def delete_user(
    session: AsyncSession, user_id: uuid.UUID, *, password_hash: str | None
) -> None:
    """Delete the account and everything that cascades from it, in the caller's transaction.

    `password_hash` is the one the caller checked; if it changed meanwhile, nothing is deleted.
    """
    user = await repository.lock_user(session, user_id)
    if user is None or user.password_hash != password_hash:
        raise UnauthorizedError("account changed during the request")
    await repository.delete_user(session, user_id)


async def account_record(session: AsyncSession, user_id: uuid.UUID) -> AccountRecord:
    """Return what the account holds about the user, for Export my data."""
    async with session.begin():
        user = await repository.find_user(session, user_id)
        if user is None:
            raise UnauthorizedError("account deleted during the request")
        sessions = await repository.list_sessions(session, user_id)
    has_password = user.password_hash is not None
    return AccountRecord(
        email=user.email,
        pending_email=user.pending_email,
        email_verified_at=user.email_verified_at,
        signs_in_with_google=user.google_sub is not None,
        has_password=has_password,
        password_changed_at=user.password_changed_at if has_password else None,
        terms_accepted_at=user.terms_accepted_at,
        created_at=user.created_at,
        sessions=[SessionRecord.model_validate(row) for row in sessions],
    )
