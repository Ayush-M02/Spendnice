"""Signing in and out. Sign-up and `/auth/me` are in the `account` module."""

from fastapi import APIRouter, Depends, Request, Response, status

from spendnice.core.audit import Client
from spendnice.core.db import DbSession
from spendnice.core.rate_limit import Limit, Limiter, RateLimit, by_ip
from spendnice.modules.auth import service
from spendnice.modules.auth.cookie import (
    clear_session_cookie,
    read_session_cookie,
    set_session_cookie,
)
from spendnice.modules.auth.schemas import SignInRequest

router = APIRouter(prefix="/auth", tags=["auth"])

SIGN_IN_PER_IP = Limit("sign_in.ip", max_hits=20, window_seconds=15 * 60)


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
