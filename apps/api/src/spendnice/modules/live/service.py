"""What an open socket does: pass on signals, and close when its session ends."""

import asyncio
import uuid
from enum import IntEnum, StrEnum

from sqlalchemy.exc import SQLAlchemyError
from starlette.websockets import WebSocket, WebSocketDisconnect

from spendnice.core.db import SessionFactory
from spendnice.core.limits import LIVE_HEARTBEAT_SECONDS, MAX_LIVE_MESSAGE_CHARS
from spendnice.core.logging import get_logger
from spendnice.modules.auth import find_session_owner
from spendnice.modules.live.hub import LiveSocket

log = get_logger(__name__)


class LiveMessage(StrEnum):
    """All a socket ever says. Data comes only from the normal API."""

    CHANGED = "changed"
    # Browsers do not show pings to a page, so this is how it knows the line is not dead.
    ALIVE = "alive"


class CloseCode(IntEnum):
    TOO_BIG = 1009
    RECONNECT = 1012
    SESSION_ENDED = 4401


async def serve(
    websocket: WebSocket,
    socket: LiveSocket,
    *,
    session_factory: SessionFactory,
    token: str | None,
    user_id: uuid.UUID,
) -> None:
    """Run an accepted socket until either side ends it."""
    tasks = [
        asyncio.create_task(_push(websocket, socket, session_factory, token, user_id)),
        asyncio.create_task(_ignore_messages(websocket)),
    ]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    try:
        code = done.pop().result()
        if code is not None:
            await websocket.close(code)
    except WebSocketDisconnect:
        # The other side left while we were sending, which is how most sockets end.
        code = None
    log.info("live.disconnected", code=code)


async def _push(
    websocket: WebSocket,
    socket: LiveSocket,
    session_factory: SessionFactory,
    token: str | None,
    user_id: uuid.UUID,
) -> CloseCode:
    # The first message makes the client load what changed before it connected.
    message = LiveMessage.CHANGED
    while True:
        if socket.is_dropped:
            return CloseCode.RECONNECT
        try:
            # Signing out is signalled too. The heartbeat catches sessions that expire.
            owner = await find_session_owner(session_factory, token)
        except (SQLAlchemyError, OSError):
            log.warning("live.session_check_failed")
            return CloseCode.RECONNECT
        if owner != user_id:
            return CloseCode.SESSION_ENDED
        await websocket.send_text(message)
        is_signal = await socket.wait(seconds=LIVE_HEARTBEAT_SECONDS)
        message = LiveMessage.CHANGED if is_signal else LiveMessage.ALIVE


async def _ignore_messages(websocket: WebSocket) -> CloseCode | None:
    """Return when the client leaves, or sends something too big to be ours."""
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return None
        if len(message.get("text") or message.get("bytes") or "") > MAX_LIVE_MESSAGE_CHARS:
            return CloseCode.TOO_BIG
