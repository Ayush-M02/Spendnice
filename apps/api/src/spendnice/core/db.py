"""Async engine, session factory and the `DbSession` dependency."""

import time
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from spendnice.core.limits import SLOW_QUERY_MS, STATEMENT_TIMEOUT_MS
from spendnice.core.logging import get_logger

log = get_logger(__name__)

type SessionFactory = async_sessionmaker[AsyncSession]


class Database:
    """Owns the connection pool. One per process."""

    def __init__(self, url: str) -> None:
        # hide_parameters keeps bound values (amounts, emails) out of error messages.
        self.engine: AsyncEngine = create_async_engine(
            url,
            hide_parameters=True,
            pool_pre_ping=True,
            connect_args={"server_settings": {"statement_timeout": str(STATEMENT_TIMEOUT_MS)}},
        )
        self.session_factory: SessionFactory = async_sessionmaker(
            self.engine, expire_on_commit=False
        )
        _log_slow_queries(self.engine)

    async def ping(self) -> None:
        """Raise if the database cannot answer a trivial query."""
        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def close(self) -> None:
        """Close every pooled connection."""
        await self.engine.dispose()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield one session per request. Services open the transaction."""
    factory: SessionFactory = request.app.state.session_factory
    async with factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_session)]


def _log_slow_queries(engine: AsyncEngine) -> None:
    # `Any`: SQLAlchemy passes driver-specific objects to these hooks.
    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def start(_conn: Any, _cursor: Any, _sql: Any, _params: Any, context: Any, _many: Any) -> None:
        context.started_at = time.perf_counter()

    @event.listens_for(engine.sync_engine, "after_cursor_execute")
    def finish(_conn: Any, _cursor: Any, sql: str, _params: Any, context: Any, _many: Any) -> None:
        duration_ms = round((time.perf_counter() - context.started_at) * 1000)
        if duration_ms > SLOW_QUERY_MS:
            # The statement holds placeholders, not values.
            log.warning("db.slow_query", duration_ms=duration_ms, statement=sql[:500])
