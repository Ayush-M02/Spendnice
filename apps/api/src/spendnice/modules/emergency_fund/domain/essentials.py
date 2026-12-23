"""The "Use my average" suggestion for monthly essentials (DATA_MODEL.md §4.6)."""

import datetime as dt
from typing import Final

from spendnice.core.dates import whole_months_before
from spendnice.core.money import Paise, mul_ratio

SUGGESTION_MONTHS: Final = 3
_ROUND_TO_PAISE: Final = 500 * 100


def last_full_months(today: dt.date) -> tuple[dt.date, dt.date]:
    """Return the first and last day of the three whole months before this one."""
    return whole_months_before(today, SUGGESTION_MONTHS)


def suggest_essentials(spent_on_essentials: Paise) -> Paise:
    """Return a month's share of three months' essential spending, to the nearest ₹500."""
    return mul_ratio(spent_on_essentials, 1, SUGGESTION_MONTHS * _ROUND_TO_PAISE) * _ROUND_TO_PAISE
