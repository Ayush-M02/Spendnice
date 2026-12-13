"""Reject state-changing requests that did not come from our own pages (SECURITY.md §8)."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from spendnice.core.errors import ForbiddenError

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class CsrfMiddleware:
    """Require a same-origin `Origin`, or `Sec-Fetch-Site` when there is no `Origin`."""

    def __init__(self, app: ASGIApp, *, app_origin: str) -> None:
        self.app = app
        self.app_origin = app_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in _SAFE_METHODS
            and not self._is_same_origin(Headers(scope=scope))
        ):
            raise ForbiddenError("cross-origin write refused")
        await self.app(scope, receive, send)

    def _is_same_origin(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        if origin is not None:
            return origin == self.app_origin
        # Neither header means a client we cannot place, so fail closed.
        return headers.get("sec-fetch-site") == "same-origin"
