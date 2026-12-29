"""Sign-up, who am I and deleting the account. Under /auth: that is what they are to callers."""

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse

from spendnice.core.audit import Client
from spendnice.core.breached_passwords import BreachCheck
from spendnice.core.db import DbSession
from spendnice.core.google import Google, GoogleEmailUnverifiedError, GoogleSignInError
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import Limit, Limiter, RateLimit, by_ip
from spendnice.core.tasks import Queue
from spendnice.modules.account import service
from spendnice.modules.account.deletion import delete_account
from spendnice.modules.account.schemas import DeleteAccountRequest, Me, SignUpRequest
from spendnice.modules.auth import (
    GOOGLE_FLOW_COOKIE,
    CurrentUser,
    ReadLimit,
    clear_google_flow_cookie,
    clear_session_cookie,
    read_google_flow,
    read_session_cookie,
    set_session_cookie,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SIGN_UP_PER_IP = Limit("sign_up.ip", max_hits=10, window_seconds=60 * 60)
GOOGLE_CALLBACK_PER_IP = Limit("google_callback.ip", max_hits=30, window_seconds=15 * 60)

log = get_logger(__name__)


@router.post(
    "/sign-up",
    operation_id="auth_sign_up",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RateLimit(SIGN_UP_PER_IP, by=by_ip))],
)
async def sign_up(
    body: SignUpRequest,
    request: Request,
    response: Response,
    session: DbSession,
    limiter: Limiter,
    breached_passwords: BreachCheck,
    client: Client,
) -> None:
    """Create an account and sign in to it."""
    token, lifetime = await service.sign_up(
        session,
        body,
        limiter=limiter,
        breached_passwords=breached_passwords,
        client=client,
        replaced_token=read_session_cookie(request),
    )
    set_session_cookie(response, token, max_age=lifetime)


@router.get("/me", operation_id="auth_me", dependencies=[ReadLimit])
async def me(user: CurrentUser, session: DbSession) -> Me:
    """Return the signed-in user."""
    return await service.describe_me(session, user)


@router.delete("/me", operation_id="auth_delete_me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    body: DeleteAccountRequest,
    response: Response,
    user: CurrentUser,
    session: DbSession,
    limiter: Limiter,
    queue: Queue,
    client: Client,
) -> None:
    """Delete the account and all its data, after checking the password. Signs out everywhere."""
    await delete_account(session, user, body, limiter=limiter, queue=queue, client=client)
    clear_session_cookie(response)


@router.get(
    "/google/callback",
    # Google sends the browser here; nothing else should call it.
    include_in_schema=False,
    dependencies=[Depends(RateLimit(GOOGLE_CALLBACK_PER_IP, by=by_ip))],
)
async def google_callback(
    request: Request,
    google: Google,
    session: DbSession,
    client: Client,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Finish signing in with Google, then go to the app, or back to sign-in with a reason."""
    problem = "cancelled" if error is not None else None
    started, keep_signed_in = None, False
    if problem is None:
        # A redirect for every outcome: this is a page the browser opens, not an API call.
        try:
            flow = read_google_flow(
                request.app.state.key_ring, request.cookies.get(GOOGLE_FLOW_COOKIE), state
            )
            keep_signed_in = flow.keep_signed_in
            if code is None:
                raise GoogleSignInError("no code from google")
            identity = await google.identify(code=code, verifier=flow.verifier, nonce=flow.nonce)
            started = await service.sign_in_with_google(
                session,
                identity,
                keep_signed_in=keep_signed_in,
                client=client,
                replaced_token=read_session_cookie(request),
            )
        except GoogleEmailUnverifiedError:
            problem = "unverified"
        except GoogleSignInError as exc:
            log.warning("auth.google_sign_in_failed", reason=exc.message)
            problem = "failed"
    target = "/wallet" if started else f"/sign-in?google_error={problem}"
    response = RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)
    clear_google_flow_cookie(response)
    if started:
        token, lifetime = started
        set_session_cookie(response, token, max_age=lifetime if keep_signed_in else None)
    return response
