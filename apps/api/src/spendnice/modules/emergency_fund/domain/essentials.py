"""The "Use my average" suggestion for monthly essentials (DATA_MODEL.md §4.6)."""

import datetime as dt
from typing import Final

from spendnice.core.money import Paise, mul_ratio

SUGGESTION_MONTHS: Final = 3
_ROUND_TO_PAISE: Final = 500 * 100


def last_full_months(today: dt.date) -> tuple[dt.date, dt.date]:
    """Return the first and last day of the three whole months before this one."""
    last = today.replace(day=1) - dt.timedelta(days=1)
    first = last.replace(day=1)
    for _ in range(SUGGESTION_MONTHS - 1):
        first = (first - dt.timedelta(days=1)).replace(day=1)
    return first, last


def suggest_essentials(spent_on_essentials: Paise) -> Paise:
    """Return a month's share of three months' essential spending, to the nearest ₹500."""
    return mul_ratio(spent_on_essentials, 1, SUGGESTION_MONTHS * _ROUND_TO_PAISE) * _ROUND_TO_PAISE
