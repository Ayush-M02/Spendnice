import asyncio
import datetime as dt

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


async def _run(url: str, *statements: str) -> list[list[tuple[object, ...]]]:
    connection = await asyncpg.connect(_dsn(url))
    try:
        return [[tuple(row) for row in await connection.fetch(sql)] for sql in statements]
    finally:
        await connection.close()


def test_budget_history_keeps_and_returns_the_budgets() -> None:
    with migrated_database() as urls:
        assert run_alembic(urls, "downgrade", "8c3f1e6a2b57").returncode == 0
        user = "00000000-0000-0000-0000-000000000001"
        asyncio.run(
            _run(
                urls.owner,
                "INSERT INTO users (id, email, password_changed_at, terms_accepted_at)"
                f" VALUES ('{user}', 'a@example.com', now(), now())",
                "INSERT INTO budget_settings VALUES"
                f" ('{user}', 4000000, 'weekly', '2026-10-01', 'weekly')",
                "INSERT INTO category_budgets (id, user_id, category_id, amount_paise, created_at)"
                f" VALUES (gen_random_uuid(), '{user}', 'food', 500000,"
                " '2026-11-30 20:00:00+00')",
            )
        )
        assert run_alembic(urls, "upgrade", "head").returncode == 0
        overall, period, categories = asyncio.run(
            _run(
                urls.owner,
                "SELECT amount_paise, period::text, start_date FROM overall_budget_changes",
                "SELECT period::text FROM category_period_changes",
                "SELECT category_id, effective_on, amount_paise FROM category_budget_changes",
            )
        )
        assert overall == [(4000000, "weekly", dt.date(2026, 10, 1))]
        assert period == [("weekly",)]
        # Added at 01:30 on 01 Dec in India.
        assert categories == [("food", dt.date(2026, 12, 1), 500000)]

        assert run_alembic(urls, "downgrade", "8c3f1e6a2b57").returncode == 0
        settings, budgets = asyncio.run(
            _run(
                urls.owner,
                "SELECT overall_amount_paise, overall_period::text, overall_start_date,"
                " category_period::text FROM budget_settings",
                "SELECT category_id, amount_paise FROM category_budgets",
            )
        )
        assert settings == [(4000000, "weekly", dt.date(2026, 10, 1), "weekly")]
        assert budgets == [("food", 500000)]
