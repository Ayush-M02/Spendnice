"""Use cases that start or finish with an emailed link."""

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.breached_passwords import BreachedPasswords, refuse_breached_password
from spendnice.core.dates import utc_now
from spendnice.core.errors import LinkExpiredError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import hash_password, hash_token
from spendnice.core.tasks import TaskQueue
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.models import TokenPurpose, User
from spendnice.modules.auth.schemas import NextStep, ResetPasswordRequest
from spendnice.modules.auth.service import SIGN_IN_PER_EMAIL, sign_in_attempts_key
from spendnice.modules.auth.tasks import SendEmailArgs, send_email

RESEND_PER_EMAIL = Limit("resend_verification.email", max_hits=3, window_seconds=60 * 60)
FORGOT_PER_EMAIL = Limit("forgot_password.email", max_hits=3, window_seconds=60 * 60)


async def resend_verification(
    session: AsyncSession, email: str, *, limiter: RateLimiter, queue: TaskQueue
) -> None:
    """Send another verification link, if the email has an account that needs one."""
    await limiter.hit(RESEND_PER_EMAIL, email)
    async with session.begin():
        user = await repository.find_user_by_email(session, email)
    await queue.defer(
        send_email, SendEmailArgs(kind=EmailKind.VERIFY_EMAIL, user_id=user.id if user else None)
    )


async def renew_verification(
    session: AsyncSession, token: str, *, limiter: RateLimiter, queue: TaskQueue
) -> NextStep:
    """Send another link to whoever holds an old one, which shows they can read the email."""
    async with session.begin():
        found = await repository.find_token(
            session, hash_token(token), purpose=TokenPurpose.VERIFY_EMAIL
        )
        user = await repository.find_user(session, found.user_id) if found else None
    if user is None:
        raise LinkExpiredError("unknown verification link")
    if user.email_verified_at is not None:
        return "sign_in"
    await limiter.hit(RESEND_PER_EMAIL, user.email)
    await queue.defer(send_email, SendEmailArgs(kind=EmailKind.VERIFY_EMAIL, user_id=user.id))
    return "check_email"


async def verify_email(session: AsyncSession, token: str, *, client: ClientInfo) -> None:
    """Mark the email as verified."""
    async with session.begin():
        user = await use_link(session, token, TokenPurpose.VERIFY_EMAIL)
        now = utc_now()
        user.email_verified_at = user.email_verified_at or now
        await repository.void_tokens(session, user.id, [TokenPurpose.VERIFY_EMAIL], now=now)
        record_audit_event(session, "auth.email_verified", client=client, user_id=user.id)
        await notify_user_changed(session, user.id)


async def forgot_password(
    session: AsyncSession,
    email: str,
    *,
    limiter: RateLimiter,
    queue: TaskQueue,
    client: ClientInfo,
) -> None:
    """Send a reset link, if the email has an account."""
    await limiter.hit(FORGOT_PER_EMAIL, email)
    async with session.begin():
        user = await repository.find_user_by_email(session, email)
        user_id = user.id if user else None
        record_audit_event(session, "auth.password_reset_requested", client=client, user_id=user_id)
    await queue.defer(send_email, SendEmailArgs(kind=EmailKind.RESET_PASSWORD, user_id=user_id))


async def reset_password(
    session: AsyncSession,
    request: ResetPasswordRequest,
    *,
    limiter: RateLimiter,
    breached_passwords: BreachedPasswords,
    hash_key: bytes,
    queue: TaskQueue,
    client: ClientInfo,
) -> None:
    """Set a new password, sign out everywhere and lift any sign-in lock."""
    token = request.token.get_secret_value()
    # Checked first without using it up, so a refused password can be corrected, and a
    # made-up link costs no hashing.
    async with session.begin():
        found = await repository.find_token(
            session, hash_token(token), purpose=TokenPurpose.RESET_PASSWORD
        )
    if found is None or found.used_at is not None or found.expires_at <= utc_now():
        raise LinkExpiredError("reset link not usable")
    await refuse_breached_password(breached_passwords, request.password, field="password")
    password_hash = await hash_password(request.password.get_secret_value())

    async with session.begin():
        user = await use_link(session, token, TokenPurpose.RESET_PASSWORD)
        now = utc_now()
        user.password_hash = password_hash
        user.password_changed_at = now
        # The link proves that they can read this email.
        user.email_verified_at = user.email_verified_at or now
        await repository.void_tokens(session, user.id, list(TokenPurpose), now=now)
        # Whoever asked for a new email may not have been them.
        user.pending_email = None
        await repository.delete_sessions(session, user.id)
        await repository.clear_failures(session, sign_in_attempts_key(hash_key, user.email))
        record_audit_event(session, "auth.password_reset", client=client, user_id=user.id)
        await notify_user_changed(session, user.id)
    await limiter.clear(SIGN_IN_PER_EMAIL, user.email)
    await queue.defer(send_email, SendEmailArgs(kind=EmailKind.PASSWORD_CHANGED, user_id=user.id))


async def use_link(session: AsyncSession, token: str, purpose: TokenPurpose) -> User:
    """Use up a link and return its user, locked, or raise `LinkExpiredError`.

    Every change to a user's links first locks the user, so two requests cannot deadlock.
    """
    token_hash = hash_token(token)
    found = await repository.find_token(session, token_hash, purpose=purpose)
    user = await repository.lock_user(session, found.user_id) if found else None
    if user is None or not await repository.use_token(
        session, user.id, token_hash, purpose=purpose, now=utc_now()
    ):
        raise LinkExpiredError("link not usable")
    return user
