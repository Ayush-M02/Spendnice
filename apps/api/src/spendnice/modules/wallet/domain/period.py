"""Which days a Wallet View covers, and which earlier days it is compared with (§4.1)."""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from spendnice.core.dates import month_range, week_range
from spendnice.core.errors import FieldMessage
from spendnice.core.limits import EARLIEST_TRANSACTION_DATE

_DAY = dt.timedelta(days=1)
_WEEK = dt.timedelta(days=7)


class PeriodMode(StrEnum):
    MONTH = "month"
    WEEK = "week"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class DateRange:
    """Both days are included."""

    date_from: dt.date
    date_to: dt.date


@dataclass(frozen=True, slots=True)
class PeriodChoice:
    """What was asked for. Anything left out means the current month or week."""

    mode: PeriodMode
    month: dt.date | None = None
    date_from: dt.date | None = None
    date_to: dt.date | None = None


@dataclass(frozen=True, slots=True)
class Period:
    mode: PeriodMode
    date_from: dt.date
    date_to: dt.date
    # The month or week is not over: `date_to` is today, not its last day.
    is_partial: bool
    # First day of the month or week either side; None where the arrow is disabled.
    earlier_from: dt.date | None
    later_from: dt.date | None


def period_problem(choice: PeriodChoice, *, today: dt.date) -> Mapping[str, str]:
    """Return field errors, named after the query parameters, unless the period is allowed."""
    if choice.mode is PeriodMode.CUSTOM:
        return _custom_problem(choice.date_from, choice.date_to, today=today)
    field, day = (
        ("m", choice.month) if choice.mode is PeriodMode.MONTH else ("from", choice.date_from)
    )
    # The future comes first: the end of the last week a date can hold cannot be worked out.
    if day is not None and day > today:
        return {field: FieldMessage.DATE_IN_FUTURE}
    if day is not None and _full_range(choice.mode, day).date_to < EARLIEST_TRANSACTION_DATE:
        return {field: FieldMessage.DATE_TOO_EARLY}
    return {}


def _custom_problem(
    date_from: dt.date | None, date_to: dt.date | None, *, today: dt.date
) -> Mapping[str, str]:
    problems = {}
    if date_from is None:
        problems["from"] = FieldMessage.DATE_MISSING
    elif date_from < EARLIEST_TRANSACTION_DATE:
        problems["from"] = FieldMessage.DATE_TOO_EARLY
    if date_to is None:
        problems["to"] = FieldMessage.DATE_MISSING
    elif date_to > today:
        problems["to"] = FieldMessage.DATE_IN_FUTURE
    if not problems and date_from and date_to and date_from > date_to:
        problems["from"] = FieldMessage.DATE_RANGE_REVERSED
    return problems


def resolve_period(choice: PeriodChoice, *, today: dt.date) -> Period:
    """Return the days to show for a choice that `period_problem` allows."""
    if choice.mode is PeriodMode.CUSTOM:
        if choice.date_from is None or choice.date_to is None:
            raise ValueError("a custom period needs both dates")
        return Period(
            mode=choice.mode,
            date_from=choice.date_from,
            date_to=choice.date_to,
            is_partial=False,
            earlier_from=None,
            later_from=None,
        )
    day = choice.month if choice.mode is PeriodMode.MONTH else choice.date_from
    full = _full_range(choice.mode, day or today)
    earlier = _full_range(choice.mode, full.date_from - _DAY)
    later_from = full.date_to + _DAY
    return Period(
        mode=choice.mode,
        date_from=full.date_from,
        date_to=min(full.date_to, today),
        is_partial=full.date_to > today,
        earlier_from=earlier.date_from if earlier.date_to >= EARLIEST_TRANSACTION_DATE else None,
        later_from=later_from if later_from <= today else None,
    )


def previous_range(period: Period) -> DateRange:
    """Return the earlier days to compare with: like with like, so never whole with part."""
    if period.mode is PeriodMode.WEEK:
        return DateRange(period.date_from - _WEEK, period.date_to - _WEEK)
    last = period.date_from - _DAY
    days_after_first = period.date_to - period.date_from
    if period.mode is PeriodMode.CUSTOM:
        return DateRange(last - days_after_first, last)
    first = last.replace(day=1)
    # The same days of the month before, which may be a shorter month.
    return DateRange(first, min(first + days_after_first, last) if period.is_partial else last)


def _full_range(mode: PeriodMode, day: dt.date) -> DateRange:
    return DateRange(*(month_range(day) if mode is PeriodMode.MONTH else week_range(day)))
