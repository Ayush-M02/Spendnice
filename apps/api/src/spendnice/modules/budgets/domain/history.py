"""Which saved budget a month uses. Every change is kept, dated with the day it was saved.

A month uses the latest change saved on or before its last day, so a change made during a month
covers the whole of it and leaves earlier months as they were (DATA_MODEL.md §4.3).
"""

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from spendnice.core.dates import month_range
from spendnice.core.money import Paise
from spendnice.modules.budgets.domain.amount import BudgetPeriod


class _Dated(Protocol):
    @property
    def effective_on(self) -> dt.date: ...


@dataclass(frozen=True, slots=True)
class OverallChange:
    effective_on: dt.date
    amount_paise: Paise
    period: BudgetPeriod
    # The first day this change counts. A later one, such as next month's, leaves the change
    # before it in force until then.
    start_date: dt.date


@dataclass(frozen=True, slots=True)
class PeriodChange:
    effective_on: dt.date
    period: BudgetPeriod


@dataclass(frozen=True, slots=True)
class CategoryChange:
    effective_on: dt.date
    # None: the budget was removed that day.
    amount_paise: Paise | None


@dataclass(frozen=True, slots=True)
class BudgetHistory:
    """Each list holds one change a day at most, oldest first."""

    overall: Sequence[OverallChange]
    category_period: Sequence[PeriodChange]
    categories: Mapping[str, Sequence[CategoryChange]]


@dataclass(frozen=True, slots=True)
class OverallBudget:
    amount_paise: Paise
    period: BudgetPeriod


def in_effect[T: _Dated](changes: Sequence[T], day: dt.date) -> T | None:
    """Return the latest change saved on or before `day`."""
    found = None
    for change in changes:
        if change.effective_on > day:
            break
        found = change
    return found


def overall_for_month(changes: Sequence[OverallChange], month: dt.date) -> OverallBudget | None:
    """Return the overall budget a month uses, or None.

    The month uses the latest change saved by its end that has started by then. A month before
    the first change's month uses that month's final budget, if its start date is this early.
    """
    if not changes:
        return None
    last_day = month_range(month)[1]
    change = _started(changes, last_day)
    if change is None:
        first = _started(changes, month_range(changes[0].effective_on)[1])
        if first is not None and first.start_date <= last_day:
            change = first
    if change is None:
        return None
    return OverallBudget(amount_paise=change.amount_paise, period=change.period)


def _started(changes: Sequence[OverallChange], day: dt.date) -> OverallChange | None:
    """The latest change saved on or before `day` whose start date is on or before it."""
    started = [change for change in changes if change.start_date <= day]
    return in_effect(started, day)


def category_period_for_month(changes: Sequence[PeriodChange], month: dt.date) -> BudgetPeriod:
    """Return the category period a month uses: monthly before the first change."""
    change = in_effect(changes, month_range(month)[1])
    return change.period if change else BudgetPeriod.MONTHLY


def category_amount_for_month(changes: Sequence[CategoryChange], month: dt.date) -> Paise | None:
    """Return a category's amount for a month, or None before it had a budget or once removed."""
    change = in_effect(changes, month_range(month)[1])
    return change.amount_paise if change else None


def categories_for_month(history: BudgetHistory, month: dt.date) -> dict[str, Paise]:
    """Return the amount, as entered, of every category budget a month uses."""
    amounts = {
        category_id: category_amount_for_month(changes, month)
        for category_id, changes in history.categories.items()
    }
    return {category_id: amount for category_id, amount in amounts.items() if amount is not None}


def current_categories(history: BudgetHistory) -> dict[str, Paise]:
    """Return the category budgets as they are now: each one's latest change, unless removed."""
    return {
        category_id: changes[-1].amount_paise
        for category_id, changes in history.categories.items()
        if changes and changes[-1].amount_paise is not None
    }
