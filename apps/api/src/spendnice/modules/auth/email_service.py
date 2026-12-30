"""Changing the email address, which takes the password and a link sent to the new one."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.crypto import KeyRing
from spendnice.core.dates import utc_now
from spendnice.core.errors import (
    ConflictError,
    ErrorCode,
    FieldMessage,
    ForbiddenError,
    LinkExpiredError,
    UnauthorizedError,
    ValidationError,
)
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.tasks import TaskQueue
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.link_service import use_link
from spendnice.modules.auth.models import TokenPurpose
from spendnice.modules.auth.password_service import require_current_password
from spendnice.modules.auth.schemas import ChangeEmailRequest, SignedInUser
from spendnice.modules.auth.service import is_signed_in_as
from spendnice.modules.auth.tasks import SendEmailArgs, notice_context, send_email

CHANGE_EMAIL_PER_USER = Limit("change_email.user", max_hits=5, window_seconds=60 * 60)
# So that several accounts cannot flood one stranger's inbox.
CHANGE_EMAIL_PER_ADDRESS = Limit("change_email.address", max_hits=3, window_seconds=60 * 60)


async def request_email_change(
    session: AsyncSession,
    current_user: SignedInUser,
    request: ChangeEmailRequest,
    *,
    limiter: RateLimiter,
    queue: TaskQueue,
    key_ring: KeyRing,
    client: ClientInfo,
) -> None:
    """Send a link to the new address. The answer is the same whether or not it is taken."""
    await limiter.hit(CHANGE_EMAIL_PER_USER, str(current_user.id))
    if request.new_email == current_user.email.lower():
        raise ValidationError(
            "email unchanged", field_errors={"new_email": FieldMessage.EMAIL_UNCHANGED}
        )
    stored_hash = await require_current_password(session, current_user.id, request.current_password)
    # After the password, so a wrong guess does not use up the address's limit.
    await limiter.hit(CHANGE_EMAIL_PER_ADDRESS, request.new_email)
    async with session.begin():
        user = await repository.lock_user(session, current_user.id)
        # A reset may have ended this session while the password was being checked.
        if user is None or user.password_hash != stored_hash:
            raise UnauthorizedError("account changed during the request")
        user.pending_email = request.new_email
        sealed_old = key_ring.encrypt(user.email, context=notice_context(user.id))
        # Only the newest request may finish, so no older link can move the account.
        await repository.void_tokens(session, user.id, [TokenPurpose.CHANGE_EMAIL], now=utc_now())
        record_audit_event(session, "auth.email_change_requested", client=client, user_id=user.id)
        await notify_user_changed(session, user.id)
    # The notice first, so it reaches the old address even if the link is used at once.
    # The worker decides between a link and a note that the address is taken.
    notice = SendEmailArgs(
        kind=EmailKind.EMAIL_CHANGE_REQUESTED, user_id=user.id, sealed_to=sealed_old
    )
    await queue.defer(send_email, notice)
    await queue.defer(send_email, SendEmailArgs(kind=EmailKind.CHANGE_EMAIL, user_id=user.id))


async def confirm_email_change(
    session: AsyncSession, token: str, *, session_token: str | None, client: ClientInfo
) -> None:
    """Use a link to move the account to the address it was sent to.

    Only for someone signed in to that account: the link alone would let an account be moved
    to a stranger's address, and keep its password, by getting the stranger to click it.
    """
    try:
        async with session.begin():
            user = await use_link(session, token, TokenPurpose.CHANGE_EMAIL)
            if not await is_signed_in_as(session, session_token, user.id):
                # Raising rolls back, so the link still works once they have signed in.
                raise ForbiddenError(
                    "not signed in as the owner", code=ErrorCode.SIGN_IN_TO_CONFIRM
                )
            new_email = user.pending_email
            if new_email is None:
                raise LinkExpiredError("no change waiting")
            if await repository.find_user_by_email(session, new_email) is not None:
                raise ConflictError("email taken since the request", code=ErrorCode.EMAIL_TAKEN)
            now = utc_now()
            user.email = new_email
            user.pending_email = None
            # The link proves they can read the new address.
            user.email_verified_at = now
            # A Google account linked through the old address must not keep its way in.
            user.google_sub = None
            # Older verify and reset links went to the old address.
            await repository.void_tokens(session, user.id, list(TokenPurpose), now=now)
            record_audit_event(session, "auth.email_changed", client=client, user_id=user.id)
            await notify_user_changed(session, user.id)
    except IntegrityError as exc:
        # Someone else took the address in the same instant.
        raise ConflictError("email taken while confirming", code=ErrorCode.EMAIL_TAKEN) from exc
