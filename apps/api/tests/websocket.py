"""A WebSocket client for an ASGI app in this event loop, which httpx does not have."""

import asyncio
from collections.abc import AsyncIterator, MutableMapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

_PATIENCE_SECONDS = 5


class HandshakeRefusedError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"handshake refused with {status}")
        self.status = status


class Socket:
    """The browser's end of a connection."""

    def __init__(self) -> None:
        # `Any`: ASGI messages are untyped dicts.
        self.to_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.from_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def next_event(self) -> dict[str, Any]:
        async with asyncio.timeout(_PATIENCE_SECONDS):
            return await self.from_app.get()

    async def receive(self) -> str:
        """Return the next message. Fails if the socket closed instead."""
        event = await self.next_event()
        assert event["type"] == "websocket.send", event
        text: str = event["text"]
        return text

    async def wait_closed(self) -> int:
        """Skip any messages left and return the code the server closed with."""
        while (event := await self.next_event())["type"] != "websocket.close":
            pass
        code: int = event["code"]
        return code

    def send(self, text: str) -> None:
        self.to_app.put_nowait({"type": "websocket.receive", "text": text})

    @property
    def has_unread(self) -> bool:
        return not self.from_app.empty()


@asynccontextmanager
async def connected(app: FastAPI, path: str, headers: dict[str, str]) -> AsyncIterator[Socket]:
    """Open a socket, or raise `HandshakeRefusedError`."""
    socket = Socket()
    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [(name.lower().encode(), value.encode()) for name, value in headers.items()],
        "client": ("127.0.0.1", 1),
        "server": ("localhost", 80),
        "subprotocols": [],
        "state": {},
        "extensions": {"websocket.http.response": {}},
    }
    socket.to_app.put_nowait({"type": "websocket.connect"})

    async def send(message: MutableMapping[str, Any]) -> None:
        socket.from_app.put_nowait(dict(message))

    task = asyncio.create_task(app(scope, socket.to_app.get, send))
    try:
        answer = await socket.next_event()
        if answer["type"] != "websocket.accept":
            raise HandshakeRefusedError(answer.get("status", 403))
        yield socket
    finally:
        socket.to_app.put_nowait({"type": "websocket.disconnect", "code": 1001})
        async with asyncio.timeout(_PATIENCE_SECONDS):
            await task
