"""Send account emails from the worker."""

import uuid

from spendnice.core.dates import utc_now
from spendnice.core.limits import RESET_LINK_LIFETIME, VERIFY_LINK_LIFETIME
from spendnice.core.logging import get_logger
from spendnice.core.security import hash_token, new_token
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context
from spendnice.modules.auth import repository
from spendnice.modules.auth.domain import emails
from spendnice.modules.auth.domain.emails import EmailKind
from spendnice.modules.auth.models import TokenPurpose

log = get_logger(__name__)

_LINKS = {
    EmailKind.VERIFY_EMAIL: (TokenPurpose.VERIFY_EMAIL, VERIFY_LINK_LIFETIME, emails.verify_email),
    EmailKind.RESET_PASSWORD: (
        TokenPurpose.RESET_PASSWORD,
        RESET_LINK_LIFETIME,
        emails.reset_password,
    ),
}


class SendEmailArgs(TaskArgs):
    kind: EmailKind
    # Null when the email has no account. Queueing the job anyway means a request takes
    # the same time whether or not the account exists.
    user_id: uuid.UUID | None


@task_with_context("auth.send_email", SendEmailArgs)
async def send_email(args: SendEmailArgs, resources: TaskResources) -> None:
    """Build and send one email. A link's token is created here, so no job or log holds it.

    A retry makes another token and leaves the first valid, in case that email did arrive.
    """
    if args.user_id is None:
        return
    async with resources.session_factory() as session, session.begin():
        user = await repository.find_user(session, args.user_id)
        if user is None or (args.kind is EmailKind.VERIFY_EMAIL and user.email_verified_at):
            log.info("auth.email_skipped", kind=args.kind)
            return
        match args.kind:
            case EmailKind.VERIFY_EMAIL | EmailKind.RESET_PASSWORD:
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
            case EmailKind.SIGN_UP_ATTEMPT:
                content = emails.sign_up_attempt(resources.app_origin)
            case EmailKind.PASSWORD_CHANGED:
                content = emails.password_changed(resources.app_origin)
    await resources.mailer.send(user.email, content)
    log.info("auth.email_sent", kind=args.kind)
