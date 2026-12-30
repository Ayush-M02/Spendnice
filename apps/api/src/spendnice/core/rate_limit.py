"""Sliding-window rate limits in Postgres (SECURITY.md §7).

Each key keeps a count per fixed window. The limit applies to the current count plus the
share of the previous window that still overlaps the last `window_seconds`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv6Network, ip_address
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Integer, Text, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.core.crypto import keyed_hash
from spendnice.core.dates import utc_now
from spendnice.core.db import SessionFactory
from spendnice.core.errors import RateLimitError
from spendnice.db.base import Base


class RateLimitWindow(Base):
    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    # Indexed on its own for the purge job.
    window_start: Mapped[datetime] = mapped_column(primary_key=True, index=True)
    count: Mapped[int] = mapped_column(Integer)


@dataclass(frozen=True, slots=True)
class Limit:
    """Allow `max_hits` per `window_seconds` for each subject of `action`."""

    action: str
    max_hits: int
    window_seconds: int


class RateLimiter:
    """Counts hits in its own short transaction, so counts survive a rolled-back request."""

    def __init__(self, session_factory: SessionFactory, hash_key: bytes) -> None:
        self._session_factory = session_factory
        self._hash_key = hash_key

    async def clear(self, limit: Limit, subject: str) -> None:
        """Forget earlier attempts."""
        async with self._session_factory() as session, session.begin():
            await session.execute(
                delete(RateLimitWindow).where(RateLimitWindow.key == self._key(limit, subject))
            )

    def _key(self, limit: Limit, subject: str) -> str:
        # Hashed so the table never holds an email or IP address.
        return keyed_hash(self._hash_key, f"{limit.action}:{subject}")

    async def hit(self, limit: Limit, subject: str, *, now: datetime | None = None) -> None:
        """Count one attempt, or raise `RateLimitError` without counting it."""
        key = self._key(limit, subject)
        timestamp = int((now or utc_now()).timestamp())
        elapsed = timestamp % limit.window_seconds
        window_start = datetime.fromtimestamp(timestamp - elapsed, UTC)
        previous_start = window_start - timedelta(seconds=limit.window_seconds)

        async with self._session_factory() as session, session.begin():
            # The upsert locks the row, so concurrent attempts for one key queue up here.
            count = await session.scalar(
                insert(RateLimitWindow)
                .values(key=key, window_start=window_start, count=1)
                .on_conflict_do_update(
                    index_elements=["key", "window_start"],
                    set_={"count": RateLimitWindow.count + 1},
                )
                .returning(RateLimitWindow.count)
            )
            previous_hits = await session.scalar(
                select(RateLimitWindow.count).where(
                    RateLimitWindow.key == key, RateLimitWindow.window_start == previous_start
                )
            )
            wait = seconds_until_allowed(
                limit, hits=(count or 1) - 1, previous_hits=previous_hits or 0, elapsed=elapsed
            )
            if wait > 0:
                # Leaving the block with an error rolls the increment back.
                raise RateLimitError(f"rate limit reached: {limit.action}", retry_after=wait)


def seconds_until_allowed(limit: Limit, *, hits: int, previous_hits: int, elapsed: int) -> int:
    """Return 0 if one more hit fits now, otherwise the seconds until it will."""
    wait = _wait_within_window(limit, hits=hits, previous_hits=previous_hits, elapsed=elapsed)
    if wait is not None:
        return wait
    # This window is full. In the next one, its hits become the previous count.
    until_next = limit.window_seconds - elapsed
    wait = _wait_within_window(limit, hits=0, previous_hits=hits, elapsed=0)
    return until_next + (limit.window_seconds if wait is None else wait)


def _wait_within_window(limit: Limit, *, hits: int, previous_hits: int, elapsed: int) -> int | None:
    """Return the wait if a hit will fit before this window ends, else None."""
    window = limit.window_seconds
    room = limit.max_hits - hits - 1
    if room < 0:
        return None
    if previous_hits * (window - elapsed) <= room * window:
        return 0
    # The smallest e where previous_hits * (window - e) <= room * window.
    allowed_at = window - (room * window) // previous_hits
    return allowed_at - elapsed if allowed_at < window else None


async def purge_expired_windows(
    session_factory: SessionFactory, *, now: datetime, keep: timedelta = timedelta(days=1)
) -> int:
    """Delete windows too old to affect any limit and return how many went."""
    async with session_factory() as session, session.begin():
        deleted = await session.scalars(
            delete(RateLimitWindow)
            .where(RateLimitWindow.window_start < now - keep)
            .returning(RateLimitWindow.count)
        )
        return len(deleted.all())


def get_rate_limiter(request: Request) -> RateLimiter:
    """Return the process-wide limiter."""
    limiter: RateLimiter = request.app.state.rate_limiter
    return limiter


# For limits on something in the body, such as an email. `RateLimit` runs before it is read.
Limiter = Annotated[RateLimiter, Depends(get_rate_limiter)]


def by_ip(request: Request) -> str:
    """Identify the caller by address. uvicorn resolves X-Forwarded-For, from Caddy only."""
    return client_network(request.client.host) if request.client else "unknown"


def client_network(host: str) -> str:
    """The address to count by: an IPv6 client owns its whole /64."""
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv4Address):
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(IPv6Network((address, 64), strict=False))


class RateLimit:
    """Route dependency: `dependencies=[Depends(RateLimit(LIMIT, by=by_ip))]`."""

    def __init__(self, limit: Limit, *, by: Callable[[Request], str]) -> None:
        self._limit = limit
        self._by = by

    async def __call__(self, request: Request) -> None:
        await get_rate_limiter(request).hit(self._limit, self._by(request))
