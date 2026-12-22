"""add emergency funds

The emergency fund calculator's four inputs, one row per user. A user without a row sees the
defaults.

Revision ID: 5b7e2c9d1a34
Revises: 2d9e6b1f4c80
Create Date: 2026-12-22 10:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b7e2c9d1a34"
down_revision: str | Sequence[str] | None = "2d9e6b1f4c80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "emergency_funds",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("essentials_paise", sa.BigInteger(), nullable=False),
        sa.Column("target_months", sa.SmallInteger(), server_default=sa.text("6"), nullable=False),
        sa.Column("current_savings_paise", sa.BigInteger(), nullable=False),
        sa.Column("monthly_contribution_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "essentials_paise >= 0 AND current_savings_paise >= 0"
            " AND monthly_contribution_paise >= 0",
            name=op.f("ck_emergency_funds_amounts_not_negative"),
        ),
        sa.CheckConstraint(
            "target_months IN (3, 6, 9, 12)", name=op.f("ck_emergency_funds_target_months_allowed")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_emergency_funds_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_emergency_funds")),
    )


def downgrade() -> None:
    op.drop_table("emergency_funds")
