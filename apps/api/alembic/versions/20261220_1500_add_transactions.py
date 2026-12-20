"""add transactions

The transactions table, with trigram search on the normalised description. Its category
must belong to its type, through a foreign key on (category_id, type).

Revision ID: 8c4f1a6e2b73
Revises: 5b0e7c2d9a41
Create Date: 2026-12-20 15:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8c4f1a6e2b73"
down_revision: str | Sequence[str] | None = "5b0e7c2d9a41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_unique_constraint(op.f("uq_categories_id_type"), "categories", ["id", "type"])
    op.create_table(
        "transactions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("description", sa.String(length=140), nullable=False),
        sa.Column("description_norm", sa.String(length=140), nullable=False),
        sa.Column(
            "type",
            postgresql.ENUM(name="transaction_type", create_type=False),
            nullable=False,
        ),
        sa.Column("category_id", sa.Text(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "payment_method",
            sa.Enum(
                "upi", "debit_card", "credit_card", "net_banking", "cash", name="payment_method"
            ),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.Enum("manual", "bank_upload", name="transaction_source"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "amount_paise > 0 AND amount_paise <= 1000000000",
            name=op.f("ck_transactions_amount_in_range"),
        ),
        sa.CheckConstraint("date >= '2026-09-01'", name=op.f("ck_transactions_date_not_too_early")),
        sa.ForeignKeyConstraint(
            ["category_id", "type"],
            ["categories.id", "categories.type"],
            name=op.f("fk_transactions_category_id_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_transactions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transactions")),
    )
    op.create_index(
        "ix_transactions_user_id_date_live",
        "transactions",
        ["user_id", sa.literal_column("date DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        op.f("ix_transactions_user_id_category_id_date"),
        "transactions",
        ["user_id", "category_id", "date"],
    )
    op.create_index(
        op.f("ix_transactions_user_id_type_date"), "transactions", ["user_id", "type", "date"]
    )
    op.create_index(
        op.f("ix_transactions_user_id_date_amount_paise"),
        "transactions",
        ["user_id", "date", "amount_paise"],
    )
    op.create_index(
        "ix_transactions_description_norm_trgm",
        "transactions",
        ["description_norm"],
        postgresql_using="gin",
        postgresql_ops={"description_norm": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_transactions_deleted_at",
        "transactions",
        ["deleted_at"],
        postgresql_where=sa.text("deleted_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("transactions")
    op.execute("DROP TYPE payment_method, transaction_source")
    op.drop_constraint(op.f("uq_categories_id_type"), "categories", type_="unique")
    # pg_trgm stays: dropping an extension could break something outside this app.
