import asyncpg
import pytest
from tests.support import DatabaseUrls, migrated_database, run_alembic


def _dsn(url: str) -> str:
    return url.replace("+asyncpg", "")


def test_models_match_migrations(database_urls: DatabaseUrls) -> None:
    result = run_alembic(database_urls, "check")
    assert result.returncode == 0, result.stdout + result.stderr


async def test_app_role_cannot_change_the_schema(database_urls: DatabaseUrls) -> None:
    connection = await asyncpg.connect(_dsn(database_urls.app))
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await connection.execute("CREATE TABLE sneaky (id int)")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await connection.execute("DROP TABLE rate_limits")
    finally:
        await connection.close()


def test_every_migration_can_be_reversed_and_reapplied() -> None:
    # Its own database, so other tests keep their schema.
    with migrated_database() as urls:
        for step in (("downgrade", "base"), ("upgrade", "head")):
            result = run_alembic(urls, *step)
            assert result.returncode == 0, result.stderr
