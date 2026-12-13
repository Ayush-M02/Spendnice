"""Run migrations over asyncpg as the schema owner."""

import asyncio

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.sql.schema import SchemaItem

from spendnice.core.config import MigrationSettings
from spendnice.db.models import Base


def include_object(
    item: SchemaItem,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: SchemaItem | None,
) -> bool:
    """Leave Procrastinate's tables alone: their SQL lives in alembic/sql."""
    table = getattr(item, "table", None)
    table_name = name if type_ == "table" else getattr(table, "name", None)
    return not (table_name or "").startswith("procrastinate_")


def run_migrations(connection: Connection) -> None:
    """Apply migrations on an open connection."""
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_object=include_object,
        compare_server_default=True,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    """Connect with the migration role and migrate."""
    settings = MigrationSettings()
    engine = create_async_engine(
        str(settings.database_migration_url), poolclass=pool.NullPool, hide_parameters=True
    )
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported: the job queue migration needs a connection.")
asyncio.run(run_online())
