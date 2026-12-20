"""The `categories` table: a copy of the registry, so transactions can point at a category."""

from sqlalchemy import CheckConstraint, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.db.base import Base, pg_enum
from spendnice.modules.categories.registry import TransactionType


class CategoryRow(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint(
            "(type = 'expense') = (color_token IS NOT NULL)", name="only_expenses_have_colours"
        ),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    type: Mapped[TransactionType] = mapped_column(pg_enum(TransactionType, "transaction_type"))
    name: Mapped[str] = mapped_column(Text)
    color_token: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(Text)
    is_essential: Mapped[bool]
    sort_order: Mapped[int] = mapped_column(SmallInteger, unique=True)
