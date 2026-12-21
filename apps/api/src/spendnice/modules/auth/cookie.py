"""The session cookie (SECURITY.md §2)."""

from datetime import timedelta

from fastapi import Response
from starlette.requests import HTTPConnection

# The __Host- prefix makes browsers insist on Secure, Path=/ and no Domain.
SESSION_COOKIE = "__Host-sn_session"
# What the Google sign-in flow must remember between leaving for Google and coming back.
GOOGLE_FLOW_COOKIE = "__Host-sn_google"
GOOGLE_FLOW_LIFETIME = timedelta(minutes=10)


def read_session_cookie(connection: HTTPConnection) -> str | None:
    """Return the session token the browser sent, with a request or to open a WebSocket."""
    return connection.cookies.get(SESSION_COOKIE)


def set_session_cookie(response: Response, token: str, *, max_age: timedelta | None) -> None:
    """Store the token. With no `max_age` the cookie ends when the browser closes."""
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=None if max_age is None else int(max_age.total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    """Make the browser forget the token."""
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="lax")


def set_google_flow_cookie(response: Response, sealed: str) -> None:
    """Lax, so the browser sends it back on the redirect from Google."""
    response.set_cookie(
        GOOGLE_FLOW_COOKIE,
        sealed,
        max_age=int(GOOGLE_FLOW_LIFETIME.total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def clear_google_flow_cookie(response: Response) -> None:
    response.delete_cookie(GOOGLE_FLOW_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
