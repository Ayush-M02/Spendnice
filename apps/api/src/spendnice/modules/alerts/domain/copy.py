"""Alert text, humorous and serious (PRODUCT_SPEC.md §6.4). Jokes only for negative states.

A humorous state has several lines; one is picked by a stable hash of the budget and the
month, so an alert keeps its words across refreshes, restarts and devices.
"""

import datetime as dt
from dataclasses import dataclass
from typing import Final

from spendnice.core.dates import format_day_month
from spendnice.core.money import Paise, format_inr
from spendnice.modules.alerts.domain.engine import AlertState, Assessment

HUMOROUS: Final[dict[AlertState, tuple[str, ...]]] = {
    AlertState.NEAR: (
        "Your {c} budget is {p}% gone with {days} still to go."
        " Your wallet is asking for a little breathing space.",
        "Easy there. {c} has used {p}% of its budget and the month isn't over yet.",
    ),
    AlertState.OVER: (
        "Congratulations! You have officially crossed your {c} budget, by {x}.",
        "Your {c} budget called. It would like a vacation. You're {x} over.",
    ),
    AlertState.REPEAT: (
        "Your budget was a suggestion. Your {c} habits took it as a challenge.",
        "At this rate, your savings account might start looking for another job.",
    ),
    AlertState.PACE: (
        "At this pace, {c} will cross its budget around {date}."
        " Plot twist available: spend a little less.",
    ),
    AlertState.OK: (
        "{c} is at just {p}% with {r} to spare. Budget goals: crushed!",
        "{c} is right on plan at {p}%. Gold star, you absolute legend!",
        "{c} is at {p}% and your wallet is smiling from ear to ear.",
        "{c} is exactly where you planned it, with {r} left. Chef's kiss!",
    ),
}
SERIOUS: Final[dict[AlertState, str]] = {
    AlertState.NEAR: "{c} has used {p}% of its budget ({s} of {b})."
    " {r} left for the remaining {days}.",
    AlertState.OVER: "{c} is over budget by {x} ({s} of {b}).",
    AlertState.REPEAT: "{c} has gone over budget in {h} of the last 3 months."
    " Consider reviewing recurring spends or adjusting this budget.",
    AlertState.PACE: "{c} spending is ahead of pace"
    " and is projected to reach its limit around {date}.",
    AlertState.OK: "{c} is on track: {p}% used, {r} remaining.",
}
# A month that ended at `near`.
CLOSED_NEAR_HUMOROUS: Final = "Close call! {c} finished the month at {p}% of its budget."
CLOSED_NEAR_SERIOUS: Final = "{c} closed the month at {p}% of budget ({s} of {b})."

OVERALL_NAME: Final = "overall"


@dataclass(frozen=True, slots=True)
class Facts:
    """What the placeholders are filled from."""

    name: str
    budget: Paise
    spent: Paise
    used_percent: int
    days_left: int


@dataclass(frozen=True, slots=True)
class AlertCopy:
    humorous: str
    serious: str


def pick(key: str, month: dt.date, count: int) -> int:
    """A stable choice among `count` lines for a budget (`overall` or a category id) and month."""
    value = 7
    for char in f"{key}{month:%Y-%m}":
        value = (value * 31 + ord(char)) % 2**32
    return value % count


def alert_copy(key: str, month: dt.date, facts: Facts, assessment: Assessment) -> AlertCopy:
    if assessment.closed_near_miss:
        humorous, serious = CLOSED_NEAR_HUMOROUS, CLOSED_NEAR_SERIOUS
    else:
        lines = HUMOROUS[assessment.state]
        humorous = lines[pick(key, month, len(lines))]
        serious = SERIOUS[assessment.state]
    values = _values(facts, assessment)
    return AlertCopy(humorous=_fill(humorous, values), serious=_fill(serious, values))


def _values(facts: Facts, assessment: Assessment) -> dict[str, str]:
    cross = assessment.projected_cross
    return {
        "c": facts.name,
        "p": str(facts.used_percent),
        "s": format_inr(facts.spent),
        "b": format_inr(facts.budget),
        "r": format_inr(max(0, facts.budget - facts.spent)),
        "x": format_inr(max(0, facts.spent - facts.budget)),
        "days": "1 day" if facts.days_left == 1 else f"{facts.days_left} days",
        "h": str(assessment.months_over),
        "date": format_day_month(cross) if cross else "",
    }


def _fill(template: str, values: dict[str, str]) -> str:
    text = template.format_map(values)
    return text[:1].upper() + text[1:]
