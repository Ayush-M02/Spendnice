"""Send account emails from the worker."""

import uuid

from spendnice.core.dates import utc_now
from spendnice.core.limits import (
    CHANGE_EMAIL_LINK_LIFETIME,
    RESET_LINK_LIFETIME,
)
from spendnice.core.logging import get_logger
from spendnice.core.security import hash_token, new_token
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain import emails
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.models import TokenPurpose

log = get_logger(__name__)

_LINKS = {
    EmailKind.RESET_PASSWORD: (
        TokenPurpose.RESET_PASSWORD,
        RESET_LINK_LIFETIME,
        emails.reset_password,
    ),
    EmailKind.CHANGE_EMAIL: (
        TokenPurpose.CHANGE_EMAIL,
        CHANGE_EMAIL_LINK_LIFETIME,
        emails.confirm_new_email,
    ),
}


class SendEmailArgs(TaskArgs):
    kind: EmailKind
    # Null when the email has no account. Queueing the job anyway means a request takes
    # the same time whether or not the account exists.
    user_id: uuid.UUID | None
    # The address when the email was asked for, encrypted with `notice_context`, for a
    # notice that must not follow the account to a new one.
    sealed_to: str | None = None


def notice_context(user_id: uuid.UUID) -> str:
    return f"email-notice:{user_id}"


@task_with_context("auth.send_email", SendEmailArgs)
async def send_email(args: SendEmailArgs, resources: TaskResources) -> None:
    """Build and send one email. A link's token is created here, so no job or log holds it.

    A retry makes another token and leaves the first valid, in case that email did arrive.
    """
    if args.user_id is None:
        return
    async with resources.session_factory() as session, session.begin():
        # Locked, so that an email change cannot void links between reading the address
        # and creating the token for it.
        user = await repository.lock_user(session, args.user_id)
        if user is None:
            log.info("auth.email_skipped", kind=args.kind)
            return
        to = user.email
        if args.sealed_to is not None:
            to = resources.key_ring.decrypt(args.sealed_to, context=notice_context(user.id))
        if args.kind is EmailKind.CHANGE_EMAIL:
            if user.pending_email is None:
                log.info("auth.email_skipped", kind=args.kind)
                return
            to = user.pending_email
        is_taken = to != user.email and await repository.find_user_by_email(session, to)
        match args.kind:
            case EmailKind.CHANGE_EMAIL if is_taken:
                # No link: the address has an account, which only its owner may learn.
                content = emails.email_in_use(resources.app_origin)
            case EmailKind.RESET_PASSWORD | EmailKind.CHANGE_EMAIL:
                purpose, lifetime, write = _LINKS[args.kind]
                token = new_token()
                repository.add_token(
                    session,
                    user.id,
                    purpose=purpose,
                    token_hash=hash_token(token),
                    expires_at=utc_now() + lifetime,
                )
                content = write(resources.app_origin, token)
            case EmailKind.PASSWORD_CHANGED:
                content = emails.password_changed(resources.app_origin)
            case EmailKind.EMAIL_CHANGE_REQUESTED:
                content = emails.email_change_requested(resources.app_origin)
    await resources.mailer.send(to, content)
    log.info("auth.email_sent", kind=args.kind)
