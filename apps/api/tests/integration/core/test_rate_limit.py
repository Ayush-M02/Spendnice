import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from spendnice.core.db import Database, SessionFactory
from spendnice.core.errors import RateLimitError
from spendnice.core.rate_limit import (
    Limit,
    RateLimiter,
    RateLimitWindow,
    purge_expired_windows,
)

LIMIT = Limit("sign_in", max_hits=3, window_seconds=900)
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


async def test_blocks_after_the_limit_until_retry_after(session_factory: SessionFactory) -> None:
    limiter = RateLimiter(session_factory, b"key")
    for _ in range(3):
        await limiter.hit(LIMIT, "a@example.com", now=START)
    with pytest.raises(RateLimitError) as caught:
        await limiter.hit(LIMIT, "a@example.com", now=START)
    await limiter.hit(LIMIT, "b@example.com", now=START)
    await limiter.hit(Limit("other", 3, 900), "a@example.com", now=START)

    wait = timedelta(seconds=caught.value.retry_after)
    with pytest.raises(RateLimitError):
        await limiter.hit(LIMIT, "a@example.com", now=START + wait - timedelta(seconds=1))
    await limiter.hit(LIMIT, "a@example.com", now=START + wait)


async def test_never_stores_the_subject(session_factory: SessionFactory) -> None:
    await RateLimiter(session_factory, b"key").hit(LIMIT, "a@example.com", now=START)
    async with session_factory() as session:
        keys = (await session.scalars(select(RateLimitWindow.key))).all()
    assert len(keys) == 1
    assert "example" not in keys[0]


async def test_concurrent_attempts_cannot_exceed_the_limit(database: Database) -> None:
    # Real connections: a shared test transaction would hide the race.
    limiter = RateLimiter(database.session_factory, b"key")
    subject = str(uuid.uuid4())
    results = await asyncio.gather(
        *(limiter.hit(LIMIT, subject, now=START) for _ in range(10)), return_exceptions=True
    )
    assert results.count(None) == 3
    assert sum(isinstance(result, RateLimitError) for result in results) == 7
    await purge_expired_windows(database.session_factory, now=START + timedelta(days=2))


async def test_purge_keeps_recent_windows(session_factory: SessionFactory) -> None:
    limiter = RateLimiter(session_factory, b"key")
    await limiter.hit(LIMIT, "x", now=START)
    await limiter.hit(LIMIT, "x", now=START + timedelta(days=2))
    assert await purge_expired_windows(session_factory, now=START + timedelta(days=2)) == 1
    assert await purge_expired_windows(session_factory, now=START + timedelta(days=2)) == 0
