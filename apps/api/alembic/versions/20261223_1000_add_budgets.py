"""add budgets

Budget settings (the overall budget and the category period), one row per user, and category
budgets. A user without a settings row has no overall budget and monthly periods.

Revision ID: 8c3f1e6a2b57
Revises: 5b7e2c9d1a34
Create Date: 2026-12-23 10:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8c3f1e6a2b57"
down_revision: str | Sequence[str] | None = "5b7e2c9d1a34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

budget_period = postgresql.ENUM("monthly", "weekly", name="budget_period", create_type=False)


def upgrade() -> None:
    budget_period.create(op.get_bind())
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


def downgrade() -> None:
    op.drop_table("category_budgets")
    op.drop_table("budget_settings")
    budget_period.drop(op.get_bind())
