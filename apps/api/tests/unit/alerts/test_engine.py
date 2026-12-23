"""Alert states at their boundaries, with integers only."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spendnice.modules.alerts.domain.engine import (
    AlertState,
    Level,
    MonthDays,
    assess,
    level,
    month_days,
)

DEC = date(2026, 12, 1)
# 10 of December's 31 days gone.
TENTH = MonthDays(first_day=DEC, days=31, elapsed=10)
WHOLE = MonthDays(first_day=DEC, days=31, elapsed=31)
BUDGET = 10_000_00


def state(
    spent: int,
    *,
    history: tuple[bool, ...] = (),
    threshold: int = 80,
    days: MonthDays = TENTH,
    overall: bool = False,
) -> AlertState:
    return assess(
        budget=BUDGET,
        spent=spent,
        history=history,
        threshold_pct=threshold,
        days=days,
        is_overall=overall,
    ).state


def test_month_days() -> None:
    assert month_days(DEC, today=date(2026, 12, 10)) == TENTH
    assert month_days(date(2026, 11, 1), today=date(2026, 12, 10)) == MonthDays(
        date(2026, 11, 1), 30, 30
    )
    assert month_days(DEC, today=date(2026, 12, 31)).is_over
    assert month_days(DEC, today=date(2026, 12, 30)).left == 1


def test_over_is_one_paise_past_the_budget() -> None:
    assert state(BUDGET, days=WHOLE) is AlertState.NEAR
    assert state(BUDGET + 1, days=WHOLE) is AlertState.OVER


@pytest.mark.parametrize("threshold", [70, 80, 90])
def test_near_starts_at_the_threshold(threshold: int) -> None:
    at = BUDGET * threshold // 100
    assert state(at - 1, threshold=threshold, days=WHOLE) is AlertState.OK
    assert state(at, threshold=threshold, days=WHOLE) is AlertState.NEAR


def test_repeat_needs_two_of_the_last_three_months_over() -> None:
    assert state(BUDGET + 1, history=(True, False, False)) is AlertState.OVER
    assert state(BUDGET + 1, history=(True, False, True)) is AlertState.REPEAT
    assert state(8_000_00, history=(True, True, True)) is AlertState.REPEAT
    # Under the threshold, history alone is not an alert.
    assert state(1_00, history=(True, True, True), days=WHOLE) is AlertState.OK


def test_pace_is_more_than_ten_percent_ahead_of_the_days() -> None:
    # 10 of 31 days: on pace is 10/31 of the budget; 1.1 times that is ₹3,548.39.
    exact_limit = BUDGET * 11 * 10 // (31 * 10)  # 354838.7 → 354838
    assert state(exact_limit) is AlertState.OK
    assert state(exact_limit + 1) is AlertState.PACE


def test_no_pace_for_the_overall_budget_a_closed_month_or_no_spending() -> None:
    assert state(5_000_00, overall=True) is AlertState.OK
    assert state(5_000_00, days=WHOLE) is AlertState.OK
    assert state(0) is AlertState.OK


def test_the_projected_crossing_date() -> None:
    # ₹4,000 in 10 days: ₹400 a day reaches ₹10,000 on day 25.
    assessed = assess(
        budget=BUDGET,
        spent=4_000_00,
        history=(),
        threshold_pct=80,
        days=TENTH,
        is_overall=False,
    )
    assert assessed.state is AlertState.PACE
    assert assessed.projected_cross == date(2026, 12, 25)
    # ₹3,700 a 10 days: 27.03 days rounds up to the 28th.
    assert assess(
        budget=BUDGET,
        spent=3_700_00,
        history=(),
        threshold_pct=80,
        days=TENTH,
        is_overall=False,
    ).projected_cross == date(2026, 12, 28)


def test_a_month_that_ended_near_is_a_close_call() -> None:
    def closed(spent: int, days: MonthDays) -> bool:
        return assess(
            budget=BUDGET,
            spent=spent,
            history=(),
            threshold_pct=80,
            days=days,
            is_overall=False,
        ).closed_near_miss

    assert closed(9_000_00, WHOLE)
    assert not closed(9_000_00, TENTH)
    assert not closed(BUDGET + 1, WHOLE)


def test_months_over_counts_the_history() -> None:
    assessed = assess(
        budget=BUDGET,
        spent=0,
        history=(True, False, True),
        threshold_pct=80,
        days=WHOLE,
        is_overall=False,
    )
    assert assessed.months_over == 2


def test_levels() -> None:
    assert level(BUDGET, 7_999_99, threshold_pct=80) is Level.UNDER
    assert level(BUDGET, 8_000_00, threshold_pct=80) is Level.NEAR
    assert level(BUDGET, BUDGET + 1, threshold_pct=80) is Level.OVER


def test_a_budget_must_be_more_than_zero() -> None:
    with pytest.raises(ValueError, match="more than"):
        assess(budget=0, spent=1, history=(), threshold_pct=80, days=TENTH, is_overall=False)


@given(
    st.integers(min_value=1, max_value=10**11),
    st.integers(min_value=1, max_value=10**11),
    st.integers(min_value=1, max_value=30),
)
def test_the_crossing_date_is_within_the_reach_of_the_rate(
    budget: int, spent: int, elapsed: int
) -> None:
    days = MonthDays(first_day=DEC, days=31, elapsed=elapsed)
    assessed = assess(
        budget=budget,
        spent=spent,
        history=(),
        threshold_pct=90,
        days=days,
        is_overall=False,
    )
    if assessed.state is AlertState.PACE:
        assert assessed.projected_cross is not None
        crossing_day = (assessed.projected_cross - DEC).days + 1
        # Spending at this rate reaches the budget on that day, and not the day before.
        assert spent * crossing_day >= budget * elapsed
        assert spent * (crossing_day - 1) < budget * elapsed
