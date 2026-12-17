"""`CurrentUser`: the only way a route learns who is asking."""

from typing import Annotated

import structlog
from fastapi import Depends, Request

from spendnice.core.db import DbSession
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
