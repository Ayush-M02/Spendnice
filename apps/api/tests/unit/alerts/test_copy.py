"""Alert copy: every template filled, picked steadily, and the breach headings."""

import re
from datetime import date

import pytest

from spendnice.modules.alerts.domain.breach import (
    breach_title,
    is_large_expense,
    large_expense_copy,
    risen,
)
from spendnice.modules.alerts.domain.copy import (
    HUMOROUS,
    SERIOUS,
    AlertCopy,
    Facts,
    alert_copy,
    pick,
)
from spendnice.modules.alerts.domain.engine import AlertState, Assessment, Level

DEC = date(2026, 12, 1)
FACTS = Facts(name="Food & Dining", budget=5_000_00, spent=5_600_00, used_percent=112, days_left=8)


def assessment(state: AlertState, *, closed: bool = False) -> Assessment:
    return Assessment(
        state=state,
        months_over=2,
        closed_near_miss=closed,
        projected_cross=date(2026, 12, 25) if state is AlertState.PACE else None,
    )


@pytest.mark.parametrize("state", list(AlertState))
def test_every_template_is_filled(state: AlertState) -> None:
    for index in range(len(HUMOROUS[state])):
        key = next(
            k for k in (f"k{i}" for i in range(500)) if pick(k, DEC, len(HUMOROUS[state])) == index
        )
        copy = alert_copy(key, DEC, FACTS, assessment(state))
        for text in (copy.humorous, copy.serious):
            assert not re.search(r"[{}]", text), text
            assert text[0].isupper()
    assert SERIOUS[state]


def test_the_spec_examples() -> None:
    over = alert_copy("food", DEC, FACTS, assessment(AlertState.OVER))
    assert over.serious == "Food & Dining is over budget by ₹600 (₹5,600 of ₹5,000)."
    assert over.humorous in {
        "Congratulations! You have officially crossed your Food & Dining budget, by ₹600.",
        "Your Food & Dining budget called. It would like a vacation. You're ₹600 over.",
    }
    pace = alert_copy("food", DEC, FACTS, assessment(AlertState.PACE))
    assert pace.serious == (
        "Food & Dining spending is ahead of pace and is projected to reach its limit around 25 Dec."
    )
    repeat = alert_copy("food", DEC, FACTS, assessment(AlertState.REPEAT))
    assert repeat.serious.startswith(
        "Food & Dining has gone over budget in 2 of the last 3 months."
    )


def test_near_counts_the_days_left() -> None:
    near = Facts(name="overall", budget=40_000_00, spent=34_000_00, used_percent=85, days_left=1)
    copy = alert_copy("overall", DEC, near, assessment(AlertState.NEAR))
    assert copy.serious == (
        "Overall has used 85% of its budget (₹34,000 of ₹40,000)."
        " ₹6,000 left for the remaining 1 day."
    )


def test_a_closed_near_month_is_a_close_call() -> None:
    near = Facts(name="Groceries", budget=6_000_00, spent=5_700_00, used_percent=95, days_left=0)
    assert alert_copy("groc", DEC, near, assessment(AlertState.NEAR, closed=True)) == AlertCopy(
        humorous="Close call! Groceries finished the month at 95% of its budget.",
        serious="Groceries closed the month at 95% of budget (₹5,700 of ₹6,000).",
    )


def test_the_pick_is_steady_and_depends_on_budget_and_month() -> None:
    assert pick("food", DEC, 4) == pick("food", DEC, 4)
    picks = {
        pick(key, month, 4)
        for key in ("food", "shop", "ent", "overall")
        for month in (DEC, date(2027, 1, 1))
    }
    assert len(picks) > 1
    # The design's hash: 7, then times 31 plus each character, kept to 32 bits.
    value = 7
    for char in "food2026-12":
        value = (value * 31 + ord(char)) % 2**32
    assert pick("food", DEC, 4) == value % 4


def test_breaches_are_rises_in_level() -> None:
    before = {"overall": Level.UNDER, "food": Level.NEAR, "shop": Level.NEAR, "ent": Level.OVER}
    after = {"overall": Level.NEAR, "food": Level.OVER, "shop": Level.NEAR, "ent": Level.OVER}
    assert risen(before, after) == ["overall", "food"]
    assert risen({"food": Level.OVER}, {"food": Level.NEAR}) == []


def test_breach_titles() -> None:
    assert breach_title("Food & Dining", Level.OVER, 112) == "Food & Dining just crossed its budget"
    assert breach_title("Food & Dining", Level.NEAR, 84) == "Food & Dining budget at 84%"
    assert breach_title(None, Level.OVER, 101) == "You just crossed your overall budget"
    assert breach_title(None, Level.NEAR, 80) == "Overall budget at 80%"
    with pytest.raises(ValueError, match="near or over"):
        breach_title(None, Level.UNDER, 10)


@pytest.mark.parametrize(
    ("before", "after", "large"),
    [
        (None, 5_000_00, True),  # a new expense at the threshold
        (None, 4_999_99, False),
        (4_000_00, 6_000_00, True),  # edited up past it
        (6_000_00, 7_000_00, False),  # already large
        (6_000_00, None, False),  # no longer an expense
    ],
)
def test_large_expenses(before: int | None, after: int | None, large: bool) -> None:
    assert is_large_expense(before, after, threshold=5_000_00) is large


def test_large_expense_copy() -> None:
    assert large_expense_copy(12_000_00, "Shopping", 5_000_00) == (
        "Large expense: ₹12,000",
        "₹12,000 on Shopping. You asked to hear about any single expense of ₹5,000 or more.",
    )
