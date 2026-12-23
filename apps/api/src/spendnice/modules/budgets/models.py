"""Budget changes, kept with the day each was saved (DATA_MODEL.md §2).

What is set now is each table's latest row; a month uses the rows in effect at its end.
"""

import datetime as dt
import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.db.base import Base, pg_enum
from spendnice.modules.budgets.domain.amount import BudgetPeriod

_PERIOD = pg_enum(BudgetPeriod, "budget_period")
# The same limit as core/limits.py: MAX_TRANSACTION_PAISE.
_AMOUNT_IN_RANGE = "amount_paise > 0 AND amount_paise <= 1000000000"


class OverallBudgetChange(Base):
    __tablename__ = "overall_budget_changes"
    __table_args__ = (
        CheckConstraint(_AMOUNT_IN_RANGE, name="amount_in_range"),
        CheckConstraint("start_date >= '2026-09-01'", name="start_date_not_too_early"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # The user's date when it was saved. A second save that day replaces the row.
    effective_on: Mapped[dt.date] = mapped_column(primary_key=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    period: Mapped[BudgetPeriod] = mapped_column(_PERIOD)
    start_date: Mapped[dt.date]


class CategoryPeriodChange(Base):
    """The period all category budgets share. Monthly before the first row."""

    __tablename__ = "category_period_changes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    effective_on: Mapped[dt.date] = mapped_column(primary_key=True)
    period: Mapped[BudgetPeriod] = mapped_column(_PERIOD)


class CategoryBudgetChange(Base):
    """The service lets only expense categories have one. A null amount removes the budget."""

    __tablename__ = "category_budget_changes"
    __table_args__ = (
        CheckConstraint(
            "amount_paise IS NULL OR (amount_paise > 0 AND amount_paise <= 1000000000)",
            name="amount_in_range",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[str] = mapped_column(Text, ForeignKey("categories.id"), primary_key=True)
    effective_on: Mapped[dt.date] = mapped_column(primary_key=True)
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
