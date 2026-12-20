"""add categories

The category registry as a table, filled here so every database has it before any transaction.
The rows are a copy of `modules/categories/registry.py` as it stood; a test keeps them equal.

Revision ID: 5b0e7c2d9a41
Revises: e38f382cd733
Create Date: 2026-12-20 10:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b0e7c2d9a41"
down_revision: str | Sequence[str] | None = "e38f382cd733"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# id, type, name, colour token, icon, essential
ROWS = (
    ("rent", "expense", "Rent & Housing", "cat-rent", "house", True),
    ("food", "expense", "Food & Dining", "cat-food", "utensils", False),
    ("groc", "expense", "Groceries", "cat-groc", "shopping-cart", True),
    ("shop", "expense", "Shopping", "cat-shop", "shopping-bag", False),
    ("trans", "expense", "Transportation", "cat-trans", "car", True),
    ("util", "expense", "Utilities", "cat-util", "zap", True),
    ("ent", "expense", "Entertainment", "cat-ent", "clapperboard", False),
    ("health", "expense", "Healthcare", "cat-health", "heart-pulse", True),
    ("edu", "expense", "Education", "cat-edu", "graduation-cap", True),
    ("oth", "expense", "Others", "cat-oth", "shapes", False),
    ("salary", "income", "Salary", None, "briefcase", False),
    ("freelance", "income", "Freelance", None, "laptop", False),
    ("interest", "income", "Interest", None, "percent", False),
    ("refund", "income", "Refund", None, "undo-2", False),
    ("oinc", "income", "Other income", None, "circle-plus", False),
    ("xsave", "transfer", "To savings & investments", None, "piggy-bank", False),
    ("xcard", "transfer", "Card bill payment", None, "credit-card", False),
    ("xcash", "transfer", "Cash withdrawal", None, "banknote", False),
    ("xself", "transfer", "Between own accounts", None, "arrow-left-right", False),
)


def upgrade() -> None:
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column(
            "type",
            sa.Enum("income", "expense", "transfer", name="transaction_type"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("color_token", sa.Text(), nullable=True),
        sa.Column("icon", sa.Text(), nullable=False),
        sa.Column("is_essential", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "(type = 'expense') = (color_token IS NOT NULL)",
            name=op.f("ck_categories_only_expenses_have_colours"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
        sa.UniqueConstraint("sort_order", name=op.f("uq_categories_sort_order")),
    )
    op.bulk_insert(
        categories,
        [
            {
                "id": id_,
                "type": kind,
                "name": name,
                "color_token": color,
                "icon": icon,
                "is_essential": essential,
                "sort_order": order,
            }
            for order, (id_, kind, name, color, icon, essential) in enumerate(ROWS, start=1)
        ],
    )


def downgrade() -> None:
    op.drop_table("categories")
    op.execute("DROP TYPE transaction_type")
