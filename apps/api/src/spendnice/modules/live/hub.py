"""The sockets open in this process, by user. Signals from other processes come via Postgres."""

import asyncio
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from spendnice.core.limits import MAX_LIVE_SOCKETS_PER_USER


class LiveSocket:
    """One open socket's mailbox. Signals that arrive while it is busy count as one."""

    def __init__(self) -> None:
        self._signalled = asyncio.Event()
        # Signals may have been missed, so the client must connect again.
        self.is_dropped = False

    def signal(self) -> None:
        self._signalled.set()

    def drop(self) -> None:
        self.is_dropped = True
        self._signalled.set()

    async def wait(self, *, seconds: int) -> bool:
        """Wait for a signal. Returns False if none came in time."""
        try:
            async with asyncio.timeout(seconds):
                await self._signalled.wait()
        except TimeoutError:
            return False
        self._signalled.clear()
        return True


class LiveHub:
    """Passes each signal to that user's sockets, and to nobody else's."""

    def __init__(self) -> None:
        self._sockets: dict[uuid.UUID, set[LiveSocket]] = {}
        self.is_listening = False

    def has_room(self, user_id: uuid.UUID) -> bool:
        """Say whether the user may open another socket."""
        return len(self._sockets.get(user_id, ())) < MAX_LIVE_SOCKETS_PER_USER

    @contextmanager
    def join(self, user_id: uuid.UUID) -> Iterator[LiveSocket]:
        """Receive the user's signals inside the block."""
        socket = LiveSocket()
        self._sockets.setdefault(user_id, set()).add(socket)
        try:
            yield socket
        finally:
            mine = self._sockets[user_id]
            mine.discard(socket)
            if not mine:
                del self._sockets[user_id]

    def signal(self, user_id: uuid.UUID) -> None:
        for socket in self._sockets.get(user_id, ()):
            socket.signal()

    def listening(self) -> None:
        """Signals arrive from now on, so sockets may open."""
        self.is_listening = True

    def stopped_listening(self) -> None:
        """Signals may be missed from now on: drop every socket, so that clients catch up."""
        self.is_listening = False
        for sockets in self._sockets.values():
            for socket in sockets:
                socket.drop()
