"""Budget amounts for a month, and how far each has been used (DATA_MODEL.md §4.3)."""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from spendnice.core.dates import days_in_month, whole_months_before
from spendnice.core.limits import EARLIEST_TRANSACTION_DATE
from spendnice.core.money import Paise, mul_ratio

_DAYS_IN_A_WEEK: Final = 7
_PERCENT: Final = 100
# The overall chart's months, ending with the chosen one.
VS_ACTUAL_MONTHS: Final = 6
# "You spent about ₹X a month": the whole months before this one that it looks at.
AVERAGE_MONTHS: Final = 3
_RUPEE: Final = 100


class BudgetPeriod(StrEnum):
    MONTHLY = "monthly"
    WEEKLY = "weekly"


def budget_for_month(amount: Paise, period: BudgetPeriod, month: dt.date) -> Paise:
    """Return a month's budget. A weekly amount counts once for every 7 days of the month."""
    if period is BudgetPeriod.MONTHLY:
        return amount
    return mul_ratio(amount, days_in_month(month), _DAYS_IN_A_WEEK)


@dataclass(frozen=True, slots=True)
class Usage:
    budget_paise: Paise
    spent_paise: Paise
    # Negative when over: the amount over is `-left_paise`.
    left_paise: Paise
    # Whole percent, rounded half up; over 100 when over budget.
    used_percent: int
    is_over: bool


def usage(budget: Paise, spent: Paise) -> Usage:
    """Return how much of a budget (more than ₹0) a month's spending has used."""
    if budget <= 0:
        raise ValueError("a budget is more than ₹0")
    return Usage(
        budget_paise=budget,
        spent_paise=spent,
        left_paise=budget - spent,
        used_percent=mul_ratio(spent, _PERCENT, budget),
        is_over=spent > budget,
    )


@dataclass(frozen=True, slots=True)
class MonthUsage:
    """A month's budgets against its spending. A budget the month did not have is left out."""

    month: dt.date
    overall: Usage | None
    categories: dict[str, Usage]


@dataclass(frozen=True, slots=True)
class Allocation:
    allocated_paise: Paise
    # What the overall budget leaves for categories without their own budget. Negative when
    # the category budgets add up to more; None without an overall budget.
    remaining_paise: Paise | None
    is_over_allocated: bool


def allocation(overall: Paise | None, category_budgets: list[Paise]) -> Allocation:
    """Compare the month's category budgets with its overall budget."""
    allocated = sum(category_budgets)
    if overall is None:
        return Allocation(allocated_paise=allocated, remaining_paise=None, is_over_allocated=False)
    return Allocation(
        allocated_paise=allocated,
        remaining_paise=overall - allocated,
        is_over_allocated=allocated > overall,
    )


@dataclass(frozen=True, slots=True)
class AverageWindow:
    date_from: dt.date
    date_to: dt.date
    months: int


def average_window(today: dt.date) -> AverageWindow | None:
    """Return the whole months, up to three, before this one and none too early."""
    first, last = whole_months_before(today, AVERAGE_MONTHS)
    first = max(first, EARLIEST_TRANSACTION_DATE.replace(day=1))
    if first > last:
        return None
    months = (last.year - first.year) * 12 + last.month - first.month + 1
    return AverageWindow(date_from=first, date_to=last, months=months)


def monthly_average(total: Paise, months: int) -> Paise:
    """Return a month's share of a total, to the nearest rupee."""
    return mul_ratio(total, 1, months * _RUPEE) * _RUPEE
