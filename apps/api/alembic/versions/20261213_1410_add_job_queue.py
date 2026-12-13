"""add job queue (Procrastinate 3.12.0)

The SQL is a copy of the package's schema, so upgrading the package cannot change what this
revision does. A later version's schema changes go in a new revision.

Downgrading drops any queued jobs.

Revision ID: 8b2e6c94d0fa
Revises: 3f1c0a7d5e21
Create Date: 2026-12-13 14:10:00+00:00
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "8b2e6c94d0fa"
down_revision: str | Sequence[str] | None = "3f1c0a7d5e21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA_SQL = Path(__file__).parents[1] / "sql" / "procrastinate_3_12_0.sql"

DROP_SQL = """
DROP TABLE procrastinate_events, procrastinate_periodic_defers, procrastinate_jobs,
    procrastinate_workers CASCADE;
DO $$
DECLARE item record;
BEGIN
    FOR item IN
        SELECT oid::regprocedure AS signature FROM pg_proc
        WHERE pronamespace = 'public'::regnamespace AND starts_with(proname, 'procrastinate_')
    LOOP
        EXECUTE format('DROP FUNCTION %s CASCADE', item.signature);
    END LOOP;
END $$;
DROP TYPE procrastinate_job_to_defer_v2, procrastinate_lock_mode,
    procrastinate_job_event_type, procrastinate_job_status;
"""


def _execute_script(sql: str) -> None:
    # SQLAlchemy prepares statements, and Postgres cannot prepare several at once, so go to
    # the asyncpg connection underneath. It is the same connection and transaction.
    connection = op.get_bind().connection.dbapi_connection
    connection.run_async(lambda asyncpg_connection: asyncpg_connection.execute(sql))  # type: ignore[union-attr]


def upgrade() -> None:
    _execute_script(SCHEMA_SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    _execute_script(DROP_SQL)
