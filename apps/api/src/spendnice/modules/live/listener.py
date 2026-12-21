"""The one Postgres connection per process that waits for signals."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import cast

import asyncpg
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from spendnice.core.live_sync import USER_CHANGED_CHANNEL
from spendnice.core.logging import get_logger
from spendnice.modules.live.hub import LiveHub

log = get_logger(__name__)

APPLICATION_NAME = "spendnice-live"
_RETRY_SECONDS = 2
# A dead network can leave a connection looking open, so ask now and then.
_PROBE_SECONDS = 30
_PROBE_TIMEOUT_SECONDS = 5
_CONNECTION_ERRORS = (
    SQLAlchemyError,
    asyncpg.PostgresError,
    asyncpg.InterfaceError,
    OSError,
    TimeoutError,
)

type _Driver = asyncpg.Connection[asyncpg.Record]


@asynccontextmanager
async def running_listener(database_url: str, hub: LiveHub) -> AsyncIterator[None]:
    """Pass signals to the hub inside the block. Never delays or stops the app starting."""
    task = asyncio.create_task(_listen_forever(database_url, hub))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


async def _listen_forever(database_url: str, hub: LiveHub) -> None:
    # Not from the shared pool, which it would shrink by one for good.
    engine = create_async_engine(
        database_url,
        hide_parameters=True,
        poolclass=NullPool,
        connect_args={"server_settings": {"application_name": APPLICATION_NAME}},
    )
    while True:
        try:
            async with engine.connect() as connection:
                raw = await connection.get_raw_connection()
                await _listen(cast("_Driver", raw.driver_connection), hub)
        except _CONNECTION_ERRORS as exc:
            # The app works without live sync, so keep trying. The message may quote values.
            log.warning("live.listener_lost", reason=type(exc).__name__)
        finally:
            hub.stopped_listening()
        await asyncio.sleep(_RETRY_SECONDS)


async def _listen(driver: _Driver, hub: LiveHub) -> None:
    """Pass on signals until the connection fails, which it raises."""
    lost = asyncio.Event()

    def on_signal(_connection: object, _pid: int, _channel: str, payload: object) -> None:
        hub.signal(uuid.UUID(str(payload)))

    driver.add_termination_listener(lambda _connection: lost.set())
    await driver.add_listener(USER_CHANGED_CHANNEL, on_signal)
    hub.listening()
    log.info("live.listening")
    while True:
        try:
            async with asyncio.timeout(_PROBE_SECONDS):
                await lost.wait()
        except TimeoutError:
            await driver.execute("SELECT 1", timeout=_PROBE_TIMEOUT_SECONDS)
        else:
            raise ConnectionResetError("postgres closed the listener's connection")
