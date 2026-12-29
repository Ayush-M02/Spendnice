"""income without a payment method, and a name for Others

Income no longer has a payment method: money coming in isn't paid with UPI or a card. The
column becomes nullable, every income row (deleted ones too) loses its method, and a check keeps
it that way. Expenses and transfers still need one.

`other_name` holds what an Others or Other income transaction was for, typed by the person and
shown in place of the category's name. Only those two categories may have one.

Revision ID: 8c4f2a9d6e13
Revises: 5b2d8e41c7a9
Create Date: 2026-12-29 10:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8c4f2a9d6e13"
down_revision: str | Sequence[str] | None = "5b2d8e41c7a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PAYMENT_METHOD = postgresql.ENUM(name="payment_method", create_type=False)


def upgrade() -> None:
    op.alter_column("transactions", "payment_method", existing_type=_PAYMENT_METHOD, nullable=True)
    op.execute("UPDATE transactions SET payment_method = NULL WHERE type = 'income'")
    op.create_check_constraint(
        op.f("ck_transactions_payment_method_unless_income"),
        "transactions",
        "(type = 'income') = (payment_method IS NULL)",
    )
    op.add_column("transactions", sa.Column("other_name", sa.String(40), nullable=True))
    op.create_check_constraint(
        op.f("ck_transactions_only_others_have_names"),
        "transactions",
        "other_name IS NULL OR category_id IN ('oth', 'oinc')",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_transactions_only_others_have_names"), "transactions", type_="check"
    )
    op.drop_column("transactions", "other_name")
    op.drop_constraint(
        op.f("ck_transactions_payment_method_unless_income"), "transactions", type_="check"
    )
    # Income had UPI by default before.
    op.execute("UPDATE transactions SET payment_method = 'upi' WHERE payment_method IS NULL")
    op.alter_column("transactions", "payment_method", existing_type=_PAYMENT_METHOD, nullable=False)
