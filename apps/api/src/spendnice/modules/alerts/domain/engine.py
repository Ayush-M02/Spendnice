"""A budget's alert state for a month (DATA_MODEL.md §4.4). Integers only."""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import Final

from spendnice.core.dates import days_in_month
from spendnice.core.money import Paise

# Pace: spending running more than 10% ahead of the month's days.
_PACE_TENTHS: Final = 11


class AlertState(StrEnum):
    OK = "ok"
    PACE = "pace"
    NEAR = "near"
    OVER = "over"
    REPEAT = "repeat"


# Display order: the most urgent first.
STATE_ORDER: Final = (
    AlertState.REPEAT,
    AlertState.OVER,
    AlertState.NEAR,
    AlertState.PACE,
    AlertState.OK,
)
# Over or near now, and over budget in this many of the last 3 months: "repeat".
REPEAT_AFTER: Final = 2


class Level(IntEnum):
    """How far spending has gone. A breach is a rise in level (DATA_MODEL.md §4.5)."""

    UNDER = 0
    NEAR = 1
    OVER = 2


@dataclass(frozen=True, slots=True)
class MonthDays:
    """How much of a month has passed, as far as today."""

    first_day: dt.date
    days: int
    elapsed: int

    @property
    def is_over(self) -> bool:
        return self.elapsed >= self.days

    @property
    def left(self) -> int:
        return self.days - self.elapsed


def month_days(month: dt.date, *, today: dt.date) -> MonthDays:
    """elapsedFraction = elapsed / days; a past month has all its days elapsed."""
    days = days_in_month(month)
    if today < month:
        elapsed = 0
    elif (today.year, today.month) == (month.year, month.month):
        elapsed = today.day
    else:
        elapsed = days
    return MonthDays(first_day=month, days=days, elapsed=elapsed)


def level(budget: Paise, spent: Paise, *, threshold_pct: int) -> Level:
    """Over budget, at or above the warning threshold, or under it."""
    if spent > budget:
        return Level.OVER
    if spent * 100 >= threshold_pct * budget:
        return Level.NEAR
    return Level.UNDER


@dataclass(frozen=True, slots=True)
class Assessment:
    state: AlertState
    # Over budget in this many of the months compared.
    months_over: int
    # The month ended at `near`: the "Close call!" copy.
    closed_near_miss: bool
    # Pace only: the day spending at this rate reaches the budget.
    projected_cross: dt.date | None


def assess(
    *,
    budget: Paise,
    spent: Paise,
    history: Sequence[bool],
    threshold_pct: int,
    days: MonthDays,
    is_overall: bool,
) -> Assessment:
    """Return a budget's state. `history` holds, per earlier month compared, whether it was
    over its own budget then."""
    if budget <= 0:
        raise ValueError("a budget is more than ₹0")
    months_over = sum(history)
    reached = level(budget, spent, threshold_pct=threshold_pct)
    projected = None
    if reached is not Level.UNDER and months_over >= REPEAT_AFTER:
        state = AlertState.REPEAT
    elif reached is Level.OVER:
        state = AlertState.OVER
    elif reached is Level.NEAR:
        state = AlertState.NEAR
    elif (
        not days.is_over
        and days.elapsed > 0
        and spent > 0
        and not is_overall
        # spent / (elapsed / days) > budget * 1.1
        and spent * days.days * 10 > budget * _PACE_TENTHS * days.elapsed
    ):
        state = AlertState.PACE
        # monthStart + ceil(budget / (spent / elapsed)) - 1 day
        projected = days.first_day + dt.timedelta(days=-(-budget * days.elapsed // spent) - 1)
    else:
        state = AlertState.OK
    return Assessment(
        state=state,
        months_over=months_over,
        closed_near_miss=days.is_over and state is AlertState.NEAR,
        projected_cross=projected,
    )
