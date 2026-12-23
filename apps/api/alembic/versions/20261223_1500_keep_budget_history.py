"""keep budget history

Every budget change is kept with the day it was saved, so earlier months keep the budgets
they had. Replaces `budget_settings` and `category_budgets`, copying what they hold:
- the overall budget, as a change dated today (its start date takes it back as far as asked);
- a weekly category period, as a change dated today (before it, monthly);
- each category budget, as a change dated the day it was added, in the user's time zone.

Revision ID: 3e9a7c51d2f8
Revises: 8c3f1e6a2b57
Create Date: 2026-12-23 15:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "3e9a7c51d2f8"
down_revision: str | Sequence[str] | None = "8c3f1e6a2b57"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

budget_period = postgresql.ENUM("monthly", "weekly", name="budget_period", create_type=False)
_AMOUNT_IN_RANGE = "amount_paise > 0 AND amount_paise <= 1000000000"


def upgrade() -> None:
    op.create_table(
        "overall_budget_changes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("period", budget_period, nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.CheckConstraint(
            _AMOUNT_IN_RANGE, name=op.f("ck_overall_budget_changes_amount_in_range")
        ),
        sa.CheckConstraint(
            "start_date >= '2026-09-01'",
            name=op.f("ck_overall_budget_changes_start_date_not_too_early"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_overall_budget_changes_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "effective_on", name=op.f("pk_overall_budget_changes")),
    )
    op.create_table(
        "category_period_changes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("period", budget_period, nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_category_period_changes_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "effective_on", name=op.f("pk_category_period_changes")),
    )
    op.create_table(
        "category_budget_changes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Text(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "amount_paise IS NULL OR (amount_paise > 0 AND amount_paise <= 1000000000)",
            name=op.f("ck_category_budget_changes_amount_in_range"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_category_budget_changes_category_id_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_category_budget_changes_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "category_id", "effective_on", name=op.f("pk_category_budget_changes")
        ),
    )
    # Plain SQL: copying rows between tables that only this migration knows about. "Today"
    # and "the day it was added" are the user's dates, as core.dates.local_date has them.
    op.execute(
        "INSERT INTO overall_budget_changes"
        " (user_id, effective_on, amount_paise, period, start_date)"
        " SELECT s.user_id, (now() AT TIME ZONE coalesce(p.timezone, 'Asia/Kolkata'))::date,"
        " s.overall_amount_paise, s.overall_period, s.overall_start_date"
        " FROM budget_settings s LEFT JOIN profiles p ON p.user_id = s.user_id"
        " WHERE s.overall_amount_paise IS NOT NULL"
    )
    op.execute(
        "INSERT INTO category_period_changes (user_id, effective_on, period)"
        " SELECT s.user_id, (now() AT TIME ZONE coalesce(p.timezone, 'Asia/Kolkata'))::date,"
        " s.category_period"
        " FROM budget_settings s LEFT JOIN profiles p ON p.user_id = s.user_id"
        " WHERE s.category_period = 'weekly'"
    )
    op.execute(
        "INSERT INTO category_budget_changes"
        " (user_id, category_id, effective_on, amount_paise)"
        " SELECT s.user_id, s.category_id,"
        " (s.created_at AT TIME ZONE coalesce(p.timezone, 'Asia/Kolkata'))::date, s.amount_paise"
        " FROM category_budgets s LEFT JOIN profiles p ON p.user_id = s.user_id"
    )
    op.drop_table("category_budgets")
    op.drop_table("budget_settings")


def downgrade() -> None:
    op.create_table(
        "budget_settings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("overall_amount_paise", sa.BigInteger(), nullable=True),
        sa.Column("overall_period", budget_period, server_default="monthly", nullable=False),
        sa.Column("overall_start_date", sa.Date(), nullable=True),
        sa.Column("category_period", budget_period, server_default="monthly", nullable=False),
        sa.CheckConstraint(
            "(overall_amount_paise IS NULL) = (overall_start_date IS NULL)",
            name=op.f("ck_budget_settings_overall_has_start_date"),
        ),
        sa.CheckConstraint(
            "overall_amount_paise > 0 AND overall_amount_paise <= 1000000000",
            name=op.f("ck_budget_settings_overall_amount_in_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_budget_settings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_budget_settings")),
    )
    op.create_table(
        "category_budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Text(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "amount_paise > 0 AND amount_paise <= 1000000000",
            name=op.f("ck_category_budgets_amount_in_range"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_category_budgets_category_id_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_category_budgets_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category_budgets")),
        sa.UniqueConstraint(
            "user_id", "category_id", name=op.f("uq_category_budgets_user_id_category_id")
        ),
    )
    # Plain SQL: what is set now is each table's latest row. Earlier rows are lost.
    op.execute(
        "INSERT INTO budget_settings"
        " (user_id, overall_amount_paise, overall_period, overall_start_date, category_period)"
        " SELECT u.user_id, o.amount_paise, coalesce(o.period, 'monthly'), o.start_date,"
        " coalesce(p.period, 'monthly')"
        " FROM (SELECT user_id FROM overall_budget_changes"
        " UNION SELECT user_id FROM category_period_changes) u"
        " LEFT JOIN LATERAL (SELECT * FROM overall_budget_changes c WHERE c.user_id = u.user_id"
        " ORDER BY effective_on DESC LIMIT 1) o ON true"
        " LEFT JOIN LATERAL (SELECT * FROM category_period_changes c WHERE c.user_id = u.user_id"
        " ORDER BY effective_on DESC LIMIT 1) p ON true"
    )
    op.execute(
        "INSERT INTO category_budgets (id, user_id, category_id, amount_paise)"
        " SELECT gen_random_uuid(), user_id, category_id, amount_paise FROM ("
        " SELECT DISTINCT ON (user_id, category_id) user_id, category_id, amount_paise"
        " FROM category_budget_changes ORDER BY user_id, category_id, effective_on DESC) latest"
        " WHERE amount_paise IS NOT NULL"
    )
    op.drop_table("category_budget_changes")
    op.drop_table("category_period_changes")
    op.drop_table("overall_budget_changes")
