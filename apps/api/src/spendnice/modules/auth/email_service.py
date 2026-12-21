"""Changing the email address, which takes the password and a link sent to the new one."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.dates import utc_now
from spendnice.core.errors import (
    ConflictError,
    ErrorCode,
    FieldMessage,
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
from spendnice.modules.auth.tasks import SendEmailArgs, send_email

CHANGE_EMAIL_PER_USER = Limit("change_email.user", max_hits=5, window_seconds=60 * 60)


async def request_email_change(
    session: AsyncSession,
    current_user: SignedInUser,
    request: ChangeEmailRequest,
    *,
    limiter: RateLimiter,
    queue: TaskQueue,
    client: ClientInfo,
) -> None:
    """Send a link to the new address. The answer is the same whether or not it is taken."""
    await limiter.hit(CHANGE_EMAIL_PER_USER, str(current_user.id))
    if request.new_email == current_user.email.lower():
        raise ValidationError(
            "email unchanged", field_errors={"new_email": FieldMessage.EMAIL_UNCHANGED}
        )
    await require_current_password(session, current_user.id, request.current_password)
    async with session.begin():
        user = await repository.lock_user(session, current_user.id)
        if user is None:
            raise UnauthorizedError("account deleted during the request")
        user.pending_email = request.new_email
        # Only the newest request may finish, so no older link can move the account.
        await repository.void_tokens(session, user.id, [TokenPurpose.CHANGE_EMAIL], now=utc_now())
        record_audit_event(session, "auth.email_change_requested", client=client, user_id=user.id)
        await notify_user_changed(session, user.id)
    # The notice first, so it reaches the old address even if the link is used at once.
    # The worker decides between a link and a note that the address is taken.
    for kind in (EmailKind.EMAIL_CHANGE_REQUESTED, EmailKind.CHANGE_EMAIL):
        await queue.defer(send_email, SendEmailArgs(kind=kind, user_id=user.id))


async def confirm_email_change(session: AsyncSession, token: str, *, client: ClientInfo) -> None:
    """Use a link to move the account to the address it was sent to."""
    try:
        async with session.begin():
            user = await use_link(session, token, TokenPurpose.CHANGE_EMAIL)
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
            # Older verify and reset links went to the old address.
            await repository.void_tokens(session, user.id, list(TokenPurpose), now=now)
            record_audit_event(session, "auth.email_changed", client=client, user_id=user.id)
            await notify_user_changed(session, user.id)
    except IntegrityError as exc:
        # Someone else took the address in the same instant.
        raise ConflictError("email taken while confirming", code=ErrorCode.EMAIL_TAKEN) from exc
