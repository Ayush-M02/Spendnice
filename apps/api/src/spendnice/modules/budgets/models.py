"""Budget settings, one row per user, and category budgets (DATA_MODEL.md §2)."""

import datetime as dt
import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.db.base import Base, Timestamps, UuidPrimaryKey, pg_enum
from spendnice.modules.budgets.domain.amount import BudgetPeriod

_PERIOD = pg_enum(BudgetPeriod, "budget_period")


class BudgetSettings(Base):
    """No row, or a row without an overall amount, means no overall budget yet."""

    __tablename__ = "budget_settings"
    __table_args__ = (
        # The same limit as core/limits.py: MAX_TRANSACTION_PAISE.
        CheckConstraint(
            "overall_amount_paise > 0 AND overall_amount_paise <= 1000000000",
            name="overall_amount_in_range",
        ),
        CheckConstraint(
            "(overall_amount_paise IS NULL) = (overall_start_date IS NULL)",
            name="overall_has_start_date",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    overall_amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    overall_period: Mapped[BudgetPeriod] = mapped_column(
        _PERIOD, server_default=BudgetPeriod.MONTHLY.value
    )
    overall_start_date: Mapped[dt.date | None]
    category_period: Mapped[BudgetPeriod] = mapped_column(
        _PERIOD, server_default=BudgetPeriod.MONTHLY.value
    )


class CategoryBudget(UuidPrimaryKey, Timestamps, Base):
    """The service lets only expense categories have one."""

    __tablename__ = "category_budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "category_id"),
        CheckConstraint("amount_paise > 0 AND amount_paise <= 1000000000", name="amount_in_range"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[str] = mapped_column(Text, ForeignKey("categories.id"))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
