"""The live sync WebSocket (SECURITY.md §8)."""

from fastapi import APIRouter
from starlette.websockets import WebSocket

from spendnice.core.db import SessionFactory
from spendnice.core.errors import ForbiddenError, RateLimitError, UnauthorizedError
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.request_context import log_context
from spendnice.modules.auth import find_session_owner, read_session_cookie
from spendnice.modules.live import service
from spendnice.modules.live.hub import LiveHub

log = get_logger(__name__)
router = APIRouter()

HANDSHAKES_PER_USER = Limit("live.user", max_hits=60, window_seconds=60)


@router.websocket("/live")
async def live(websocket: WebSocket) -> None:
    """Say "changed" whenever the signed-in user's data changes. Never sends the data itself.

    The CSRF middleware and CORS do not cover WebSockets, so every check is here. An error
    raised before `accept` refuses the handshake with its usual status.
    """
    state = websocket.app.state
    hub: LiveHub = state.live_hub
    limiter: RateLimiter = state.rate_limiter
    session_factory: SessionFactory = state.session_factory

    if websocket.headers.get("origin") != state.app_origin:
        raise ForbiddenError("cross-origin socket refused")
    token = read_session_cookie(websocket)
    # Not `CurrentUser`, which counts as activity: an open tab must not keep a session alive.
    user_id = await find_session_owner(session_factory, token)
    if user_id is None:
        raise UnauthorizedError("no valid session")
    with log_context(user_id=str(user_id)):
        await limiter.hit(HANDSHAKES_PER_USER, str(user_id))
        if not hub.is_listening:
            # Signals would be missed. The client tries again shortly.
            log.info("live.refused_while_not_listening")
            await websocket.close()
            return
        if not hub.has_room(user_id):
            raise RateLimitError("too many live sockets", retry_after=60)
        with hub.join(user_id) as socket:
            await websocket.accept()
            log.info("live.connected")
            await service.serve(
                websocket,
                socket,
                session_factory=session_factory,
                token=token,
                user_id=user_id,
            )
