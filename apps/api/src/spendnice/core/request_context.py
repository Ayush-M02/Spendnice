"""Ids that follow a request or job through logs, errors and deferred tasks."""

from collections.abc import Iterator
from contextlib import contextmanager

import structlog


@contextmanager
def log_context(**ids: str | int | None) -> Iterator[None]:
    """Attach ids to every log line written inside the block. `None` values are skipped."""
    present = {key: value for key, value in ids.items() if value is not None}
    with structlog.contextvars.bound_contextvars(**present):
        yield


def current_request_id() -> str | None:
    """Return the id of the request (or the request that deferred this job), if any."""
    return _current("request_id")


def current_user_id() -> str | None:
    """Return the signed-in user's internal id, if bound."""
    return _current("user_id")


def _current(key: str) -> str | None:
    value = structlog.contextvars.get_contextvars().get(key)
    return None if value is None else str(value)
