"""Use cases that span auth, profile and preferences."""

from datetime import timedelta

from pydantic import TypeAdapter
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.breached_passwords import BreachedPasswords, refuse_breached_password
from spendnice.core.dates import local_date
from spendnice.core.errors import ConflictError, ErrorCode
from spendnice.core.google import GoogleEmailUnverifiedError, GoogleIdentity, GoogleSignInError
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.security import hash_password
from spendnice.core.validators import FullName
from spendnice.modules.account.schemas import Me, SignUpRequest
from spendnice.modules.auth import (
    SignedInUser,
    SignUpOutcome,
    create_user,
    link_google_identity,
    start_session,
)
from spendnice.modules.preferences import create_default_preferences, get_preferences
from spendnice.modules.profile import create_profile, get_profile

SIGN_UP_PER_EMAIL = Limit("sign_up.email", max_hits=3, window_seconds=60 * 60)


async def sign_up(
    session: AsyncSession,
    request: SignUpRequest,
    *,
    limiter: RateLimiter,
    breached_passwords: BreachedPasswords,
    client: ClientInfo,
    replaced_token: str | None,
) -> tuple[str, timedelta]:
    """Create an account and sign it in. Returns the session token and lifetime.

    The email is not verified: a taken one is refused, which says that it has an account.
    """
    await refuse_breached_password(breached_passwords, request.password, field="password")
    # After the check, so that choosing a better password does not use up the limit.
    await limiter.hit(SIGN_UP_PER_EMAIL, request.email)
    password_hash = await hash_password(request.password.get_secret_value())
    async with session.begin():
        outcome = await create_account(
            session,
            full_name=request.full_name,
            email=request.email,
            password_hash=password_hash,
            client=client,
        )
        started = (
            await start_session(
                session,
                outcome.user_id,
                keep_signed_in=True,
                client=client,
                replaced_token=replaced_token,
            )
            if outcome.is_new and outcome.user_id is not None
            else None
        )
    # Outside the transaction, so that the attempt stays in the audit log.
    if started is None:
        raise ConflictError("sign-up with a taken email", code=ErrorCode.EMAIL_REGISTERED)
    return started


async def create_account(
    session: AsyncSession,
    *,
    full_name: str,
    email: str,
    password_hash: str | None,
    client: ClientInfo,
    google_sub: str | None = None,
) -> SignUpOutcome:
    """Add a user with their profile and default preferences, in the caller's transaction."""
    outcome = await create_user(
        session, email=email, password_hash=password_hash, client=client, google_sub=google_sub
    )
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
        pending_email=user.pending_email,
        password_changed_on=local_date(changed_at, profile) if changed_at else None,
        theme=preferences.theme,
        photo_url=profile.photo_url,
    )


_FULL_NAME: TypeAdapter[str] = TypeAdapter(FullName)


async def sign_in_with_google(
    session: AsyncSession,
    identity: GoogleIdentity,
    *,
    keep_signed_in: bool,
    client: ClientInfo,
    replaced_token: str | None,
) -> tuple[str, timedelta]:
    """Sign in the account for this Google identity, linking or creating it as needed.

    Signing in with Google accepts the Terms, which the button says.
    """
    if not identity.email_verified:
        raise GoogleEmailUnverifiedError("google has not verified this email")
    try:
        async with session.begin():
            user_id = await link_google_identity(session, identity, client=client)
            if user_id is None:
                if not identity.is_authoritative:
                    # Someone who had the address before could get in ahead of its owner.
                    raise GoogleEmailUnverifiedError("google is not authoritative for this email")
                outcome = await create_account(
                    session,
                    full_name=_full_name(identity),
                    email=identity.email,
                    password_hash=None,
                    client=client,
                    google_sub=identity.sub,
                )
                if not outcome.is_new or outcome.user_id is None:
                    raise GoogleSignInError("email taken while signing in")
                user_id = outcome.user_id
            started = await start_session(
                session,
                user_id,
                keep_signed_in=keep_signed_in,
                client=client,
                replaced_token=replaced_token,
            )
            record_audit_event(session, "auth.google_sign_in", client=client, user_id=user_id)
    except IntegrityError as exc:
        # The same Google account, signing in twice at once.
        raise GoogleSignInError("google account linked twice at once") from exc
    return started


def _full_name(identity: GoogleIdentity) -> str:
    """Google's name for the person, or the start of their email if it has none we accept."""
    for candidate in (identity.name, identity.email.partition("@")[0]):
        try:
            return _FULL_NAME.validate_python(candidate or "")
        except PydanticValidationError:
            continue
    return "Spendnice user"
