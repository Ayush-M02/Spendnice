"""Request id, access log, error boundary and body limit, as plain ASGI middleware.

Order, outermost first: RequestId, AccessLog, ErrorBoundary, Csrf, BodyLimit.
"""

import re
import time
import uuid
from collections.abc import Mapping
from fnmatch import fnmatchcase

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from spendnice.core.error_handlers import response_for
from spendnice.core.errors import PayloadTooLargeError
from spendnice.core.logging import get_logger
from spendnice.core.request_context import log_context

log = get_logger(__name__)

REQUEST_ID_HEADER = "x-request-id"
# Anything else could inject text into the logs.
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


class RequestIdMiddleware:
    """Bind a request id to the log context and echo it in the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        supplied = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = supplied if _VALID_REQUEST_ID.fullmatch(supplied) else str(uuid.uuid4())

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
                headers.setdefault("Cache-Control", "private, no-store")
            await send(message)

        with log_context(request_id=request_id):
            await self.app(scope, receive, send_with_headers)


class AccessLogMiddleware:
    """Write one line per request, with the route template rather than the real path."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        status = 0
        started_at = time.perf_counter()

        async def watch_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch_status)
        finally:
            log.info(
                "request.completed",
                method=scope["method"],
                path=_path_template(scope),
                status=status,
                duration_ms=round((time.perf_counter() - started_at) * 1000),
            )


def _path_template(scope: Scope) -> str:
    # `route.path` lacks the prefixes of the routers it was included through. FastAPI keeps
    # the full template here; test_access_log_shows_the_full_route_template guards upgrades.
    context = scope.get("fastapi", {}).get("effective_route_context")
    path = getattr(context or scope.get("route"), "path", None)
    return path if isinstance(path, str) else "unmatched"


class ErrorBoundaryMiddleware:
    """Answer with the error envelope when middleware refuses a request or code crashes.

    FastAPI's handlers cover routes only. Starlette's own catch-all sits outside every
    middleware, so its response would carry no request id and the error would be logged twice.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def watch_start(message: Message) -> None:
            nonlocal response_started
            response_started = response_started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, watch_start)
        except Exception as exc:
            if response_started:
                # Too late for an error body. The server logs it and drops the connection.
                raise
            await response_for(exc)(scope, receive, send)


class BodyLimitMiddleware:
    """Cap request bodies by declared size, then by the bytes that actually arrive."""

    def __init__(
        self, app: ASGIApp, *, default_limit: int, limits_by_pattern: Mapping[str, int]
    ) -> None:
        self.app = app
        self.default_limit = default_limit
        self.limits_by_pattern = limits_by_pattern

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = self._limit_for(scope["path"])
        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdecimal() and int(declared) > limit:
            raise PayloadTooLargeError("declared body too large", meta={"limit": limit})
        received = 0

        async def receive_capped() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                # HTTPException because FastAPI turns any other error here into a 400.
                raise HTTPException(413)
            return message

        await self.app(scope, receive_capped, send)

    def _limit_for(self, path: str) -> int:
        for pattern, limit in self.limits_by_pattern.items():
            if fnmatchcase(path, pattern):
                return limit
        return self.default_limit
