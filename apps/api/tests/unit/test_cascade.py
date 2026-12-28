"""Deleting a user must reach every table that holds their data (SECURITY.md §10)."""

from spendnice.db.models import Base

# Kept for a year after the account goes, with no foreign key on purpose (DATA_MODEL.md).
OUTLIVES_THE_ACCOUNT = {"audit_events"}


def test_every_user_id_cascades_from_users() -> None:
    problems = []
    for table in Base.metadata.sorted_tables:
        column = table.columns.get("user_id")
        if column is None or table.name in OUTLIVES_THE_ACCOUNT:
            continue
        keys = [key for key in column.foreign_keys if key.target_fullname == "users.id"]
        if not keys or keys[0].ondelete != "CASCADE":
            problems.append(table.name)
    assert problems == []


def test_the_check_sees_the_tables() -> None:
    names = {table.name for table in Base.metadata.sorted_tables}
    assert {"transactions", "attachments", "sessions", "overall_budget_changes"} <= names
