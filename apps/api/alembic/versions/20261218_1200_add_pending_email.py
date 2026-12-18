"""add pending email

The address someone asked to move their account to, until they use the link sent to it.

Revision ID: e38f382cd733
Revises: 1cabbc504493
Create Date: 2026-12-18 12:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e38f382cd733"
down_revision: str | Sequence[str] | None = "1cabbc504493"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("pending_email", postgresql.CITEXT(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "pending_email")
