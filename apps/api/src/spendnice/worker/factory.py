"""Build the Procrastinate app. Import every module that declares tasks here."""

import procrastinate

from spendnice.core.config import Settings
from spendnice.core.tasks import TaskResources, create_task_app
from spendnice.modules import account, auth
from spendnice.worker import periodic

# Importing a module registers its tasks.
TASK_MODULES = (account, auth, periodic)


def build_task_app(settings: Settings, resources: TaskResources | None = None) -> procrastinate.App:
    """Return an app that can queue jobs and, given resources, run them."""
    # Procrastinate has no asyncpg connector, so jobs use psycopg on the same database.
    dsn = (
        str(settings.database_url)
        .replace("postgresql+asyncpg://", "postgresql://", 1)
        # asyncpg and psycopg name the same option differently.
        .replace("ssl=verify-full", "sslmode=verify-full")
    )
    return create_task_app(
        procrastinate.PsycopgConnector(conninfo=dsn, min_size=1, max_size=5), resources
    )
