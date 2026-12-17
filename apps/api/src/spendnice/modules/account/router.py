"""Sign-up and who am I. Under /auth because that is what they are to callers."""

from fastapi import APIRouter, Depends, status

from spendnice.core.audit import Client
from spendnice.core.breached_passwords import BreachCheck
from spendnice.core.db import DbSession
from spendnice.core.rate_limit import Limit, Limiter, RateLimit, by_ip
from spendnice.modules.account import service
from spendnice.modules.account.schemas import Me, SignUpRequest, SignUpResult
from spendnice.modules.auth import CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])

SIGN_UP_PER_IP = Limit("sign_up.ip", max_hits=10, window_seconds=60 * 60)


@router.post(
    "/sign-up",
    operation_id="auth_sign_up",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit(SIGN_UP_PER_IP, by=by_ip))],
)
async def sign_up(
    body: SignUpRequest,
    session: DbSession,
    limiter: Limiter,
    breached_passwords: BreachCheck,
    client: Client,
) -> SignUpResult:
    """Create an account. It does not sign in, because that would reveal a taken email."""
    await service.sign_up(
        session, body, limiter=limiter, breached_passwords=breached_passwords, client=client
    )
    return SignUpResult()


@router.get("/me", operation_id="auth_me")
async def me(user: CurrentUser, session: DbSession) -> Me:
    """Return the signed-in user."""
    return await service.describe_me(session, user)
