"""`CurrentUser`: the only way a route learns who is asking."""

from typing import Annotated

import structlog
from fastapi import Depends, Request

from spendnice.core.db import DbSession
from spendnice.core.rate_limit import Limit, Limiter
from spendnice.modules.auth import service
from spendnice.modules.auth.cookie import read_session_cookie
from spendnice.modules.auth.schemas import SignedInUser


async def get_current_user(request: Request, session: DbSession) -> SignedInUser:
    """Authenticate the session cookie and add the user's id to every later log line."""
    user = await service.authenticate(session, read_session_cookie(request))
    # Each request runs in its own context, so this cannot leak into another one.
    structlog.contextvars.bind_contextvars(user_id=str(user.id))
    return user


CurrentUser = Annotated[SignedInUser, Depends(get_current_user)]
# For a router whose routes are all private, so that none can be left open by mistake:
# `APIRouter(dependencies=[SignedIn])`. The session is still read once per request.
SignedIn = Depends(get_current_user)

WRITES_PER_USER = Limit("writes.user", max_hits=120, window_seconds=60)


async def limit_writes(user: CurrentUser, limiter: Limiter) -> None:
    """Count a write against the signed-in user."""
    await limiter.hit(WRITES_PER_USER, str(user.id))


# For every route that changes data and has no stricter limit: `dependencies=[WriteLimit]`.
WriteLimit = Depends(limit_writes)

# Well above what several open tabs ask for, live refreshes included.
READS_PER_USER = Limit("reads.user", max_hits=3000, window_seconds=60)


async def limit_reads(user: CurrentUser, limiter: Limiter) -> None:
    """Count a read against the signed-in user."""
    await limiter.hit(READS_PER_USER, str(user.id))


# For every route that reads the user's data.
ReadLimit = Depends(limit_reads)
