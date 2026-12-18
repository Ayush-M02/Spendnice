"""Use cases that span auth, profile and preferences."""

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo
from spendnice.core.breached_passwords import BreachedPasswords, refuse_breached_password
from spendnice.core.dates import local_date
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import hash_password
from spendnice.core.tasks import TaskQueue
from spendnice.modules.account.schemas import Me, SignUpRequest
from spendnice.modules.auth import SignedInUser, SignUpOutcome, create_user, send_sign_up_email
from spendnice.modules.preferences import create_default_preferences, get_preferences
from spendnice.modules.profile import create_profile, get_profile

SIGN_UP_PER_EMAIL = Limit("sign_up.email", max_hits=3, window_seconds=60 * 60)


async def sign_up(
    session: AsyncSession,
    request: SignUpRequest,
    *,
    limiter: RateLimiter,
    breached_passwords: BreachedPasswords,
    queue: TaskQueue,
    client: ClientInfo,
) -> None:
    """Create an account. Callers cannot tell whether the email already had one."""
    await refuse_breached_password(breached_passwords, request.password, field="password")
    # After the check, so that choosing a better password does not use up the limit.
    await limiter.hit(SIGN_UP_PER_EMAIL, request.email)
    # Hashed even when the email turns out to be taken, so both answers take about as long.
    password_hash = await hash_password(request.password.get_secret_value())
    async with session.begin():
        outcome = await create_account(
            session,
            full_name=request.full_name,
            email=request.email,
            password_hash=password_hash,
            client=client,
        )
    await send_sign_up_email(queue, outcome)


async def create_account(
    session: AsyncSession, *, full_name: str, email: str, password_hash: str, client: ClientInfo
) -> SignUpOutcome:
    """Add a user with their profile and default preferences, in the caller's transaction."""
    outcome = await create_user(session, email=email, password_hash=password_hash, client=client)
    if outcome.is_new and outcome.user_id is not None:
        create_profile(session, outcome.user_id, full_name=full_name)
        create_default_preferences(session, outcome.user_id)
    return outcome


async def describe_me(session: AsyncSession, user: SignedInUser) -> Me:
    """Return what the app shell shows about the signed-in user."""
    profile = await get_profile(session, user.id)
    preferences = await get_preferences(session, user.id)
    changed_at = user.password_changed_at
    return Me(
        id=user.id,
        full_name=profile.full_name,
        email=user.email,
        is_email_verified=user.is_email_verified,
        pending_email=user.pending_email,
        password_changed_on=local_date(changed_at, profile) if changed_at else None,
        theme=preferences.theme,
        photo_url=profile.photo_url,
    )
