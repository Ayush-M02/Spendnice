"""Signing in and out, emailed links and passwords.

Sign-up and `/auth/me` are in the `account` module.
"""

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse

from spendnice.core.audit import Client
from spendnice.core.breached_passwords import BreachCheck
from spendnice.core.db import DbSession
from spendnice.core.errors import UnauthorizedError
from spendnice.core.google import Google
from spendnice.core.rate_limit import Limit, Limiter, RateLimit, by_ip
from spendnice.core.tasks import Queue
from spendnice.modules.auth import (
    email_service,
    google_service,
    link_service,
    password_service,
    service,
)
from spendnice.modules.auth.cookie import (
    clear_session_cookie,
    read_session_cookie,
    set_google_flow_cookie,
    set_session_cookie,
)
from spendnice.modules.auth.deps import CurrentUser
from spendnice.modules.auth.schemas import (
    ChangeEmailRequest,
    ChangePasswordRequest,
    CheckEmail,
    EmailRequest,
    LinkRenewal,
    LinkRequest,
    ResetPasswordRequest,
    SignInRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SIGN_IN_PER_IP = Limit("sign_in.ip", max_hits=20, window_seconds=15 * 60)
RESEND_PER_IP = Limit("resend_verification.ip", max_hits=10, window_seconds=60 * 60)
FORGOT_PER_IP = Limit("forgot_password.ip", max_hits=10, window_seconds=60 * 60)
USE_LINK_PER_IP = Limit("use_link.ip", max_hits=20, window_seconds=15 * 60)
GOOGLE_PER_IP = Limit("google.ip", max_hits=30, window_seconds=15 * 60)
CHANGE_EMAIL_PER_IP = Limit("change_email.ip", max_hits=10, window_seconds=60 * 60)


@router.post(
    "/sign-in",
    operation_id="auth_sign_in",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RateLimit(SIGN_IN_PER_IP, by=by_ip))],
)
async def sign_in(
    body: SignInRequest,
    request: Request,
    response: Response,
    session: DbSession,
    limiter: Limiter,
    client: Client,
) -> None:
    """Start a session and set its cookie."""
    token, lifetime = await service.sign_in(
        session,
        body,
        limiter=limiter,
        hash_key=request.app.state.hash_key,
        client=client,
        replaced_token=read_session_cookie(request),
    )
    set_session_cookie(response, token, max_age=lifetime if body.keep_signed_in else None)


@router.post("/sign-out", operation_id="auth_sign_out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(
    request: Request, response: Response, session: DbSession, client: Client
) -> None:
    """End the session, if any. Safe to repeat."""
    await service.sign_out(session, read_session_cookie(request), client=client)
    clear_session_cookie(response)


@router.post(
    "/resend-verification",
    operation_id="auth_resend_verification",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit(RESEND_PER_IP, by=by_ip))],
)
async def resend_verification(
    body: EmailRequest, session: DbSession, limiter: Limiter, queue: Queue
) -> CheckEmail:
    """Send another verification link."""
    await link_service.resend_verification(session, body.email, limiter=limiter, queue=queue)
    return CheckEmail()


@router.post(
    "/renew-verification",
    operation_id="auth_renew_verification",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit(RESEND_PER_IP, by=by_ip))],
)
async def renew_verification(
    body: LinkRequest, session: DbSession, limiter: Limiter, queue: Queue
) -> LinkRenewal:
    """Exchange an expired verification link for a new one, sent to the same email."""
    next_step = await link_service.renew_verification(
        session, body.token.get_secret_value(), limiter=limiter, queue=queue
    )
    return LinkRenewal(next_step=next_step)


@router.post(
    "/verify-email",
    operation_id="auth_verify_email",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RateLimit(USE_LINK_PER_IP, by=by_ip))],
)
async def verify_email(body: LinkRequest, session: DbSession, client: Client) -> None:
    """Use a verification link. Does not sign in."""
    await link_service.verify_email(session, body.token.get_secret_value(), client=client)


@router.post(
    "/forgot-password",
    operation_id="auth_forgot_password",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit(FORGOT_PER_IP, by=by_ip))],
)
async def forgot_password(
    body: EmailRequest, session: DbSession, limiter: Limiter, queue: Queue, client: Client
) -> CheckEmail:
    """Send a password reset link."""
    await link_service.forgot_password(
        session, body.email, limiter=limiter, queue=queue, client=client
    )
    return CheckEmail()


@router.post(
    "/reset-password",
    operation_id="auth_reset_password",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RateLimit(USE_LINK_PER_IP, by=by_ip))],
)
async def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    response: Response,
    session: DbSession,
    limiter: Limiter,
    breached_passwords: BreachCheck,
    queue: Queue,
    client: Client,
) -> None:
    """Use a reset link to set a new password. Signs out everywhere, including here."""
    await link_service.reset_password(
        session,
        body,
        limiter=limiter,
        breached_passwords=breached_passwords,
        hash_key=request.app.state.hash_key,
        queue=queue,
        client=client,
    )
    clear_session_cookie(response)


@router.post(
    "/change-password",
    operation_id="auth_change_password",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def change_password(
    body: ChangePasswordRequest,
    user: CurrentUser,
    request: Request,
    response: Response,
    session: DbSession,
    limiter: Limiter,
    breached_passwords: BreachCheck,
    queue: Queue,
    client: Client,
) -> None:
    """Change the password. Signs out other devices and replaces this one's cookie."""
    session_token = read_session_cookie(request)
    if session_token is None:
        raise UnauthorizedError("no session cookie")
    token, max_age = await password_service.change_password(
        session,
        user,
        body,
        session_token=session_token,
        limiter=limiter,
        breached_passwords=breached_passwords,
        queue=queue,
        client=client,
    )
    set_session_cookie(response, token, max_age=max_age)


@router.post(
    "/change-email",
    operation_id="auth_change_email",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit(CHANGE_EMAIL_PER_IP, by=by_ip))],
)
async def change_email(
    body: ChangeEmailRequest,
    user: CurrentUser,
    session: DbSession,
    limiter: Limiter,
    queue: Queue,
    client: Client,
) -> CheckEmail:
    """Send a link to a new address. The email changes when it is used."""
    await email_service.request_email_change(
        session, user, body, limiter=limiter, queue=queue, client=client
    )
    return CheckEmail()


@router.post(
    "/confirm-email",
    operation_id="auth_confirm_email",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RateLimit(USE_LINK_PER_IP, by=by_ip))],
)
async def confirm_email(body: LinkRequest, session: DbSession, client: Client) -> None:
    """Use a link to move the account to a new address. Works without a session."""
    await email_service.confirm_email_change(session, body.token.get_secret_value(), client=client)


@router.get(
    "/google/start",
    operation_id="auth_google_start",
    status_code=status.HTTP_303_SEE_OTHER,
    response_class=RedirectResponse,
    dependencies=[Depends(RateLimit(GOOGLE_PER_IP, by=by_ip))],
)
async def google_start(
    request: Request, google: Google, keep_signed_in: bool = True
) -> RedirectResponse:
    """Send the browser to Google. A link to follow, not a call: 404 until Google is set up."""
    url, sealed = google_service.start_google_sign_in(
        google, request.app.state.key_ring, keep_signed_in=keep_signed_in
    )
    response = RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)
    set_google_flow_cookie(response, sealed)
    return response
