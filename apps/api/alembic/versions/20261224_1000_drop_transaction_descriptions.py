"""drop transaction descriptions from view

Descriptions are no longer typed, shown or searched. The columns stay for statement imports
(M5), which keep the bank's text to spot duplicates, so they become nullable; a transaction
typed in by hand has none. Existing descriptions are kept as they are. The trigram index only
served search, so it goes.

Revision ID: 5b2d8e41c7a9
Revises: 3e9a7c51d2f8
Create Date: 2026-12-24 10:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b2d8e41c7a9"
down_revision: str | Sequence[str] | None = "3e9a7c51d2f8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(
        "ix_transactions_description_norm_trgm",
        table_name="transactions",
        postgresql_using="gin",
        postgresql_ops={"description_norm": "gin_trgm_ops"},
    )
    op.alter_column("transactions", "description", existing_type=sa.String(140), nullable=True)
    op.alter_column("transactions", "description_norm", existing_type=sa.String(140), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE transactions SET description = '' WHERE description IS NULL")
    op.execute("UPDATE transactions SET description_norm = '' WHERE description_norm IS NULL")
    op.alter_column(
        "transactions", "description_norm", existing_type=sa.String(140), nullable=False
    )
    op.alter_column("transactions", "description", existing_type=sa.String(140), nullable=False)
    op.create_index(
        "ix_transactions_description_norm_trgm",
        "transactions",
        ["description_norm"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"description_norm": "gin_trgm_ops"},
    )
