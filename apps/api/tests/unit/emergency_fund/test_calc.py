"""The emergency fund calculator's result and the essentials suggestion."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spendnice.modules.emergency_fund.domain.calc import (
    FundGoal,
    FundInputs,
    FundResult,
    FundStatus,
    fund_result,
)
from spendnice.modules.emergency_fund.domain.essentials import (
    last_full_months,
    suggest_essentials,
)

TODAY = date(2026, 12, 22)
RUPEE = 100


def result(essentials: int, months: int, saved: int, monthly: int) -> FundResult:
    inputs = FundInputs(essentials * RUPEE, months, saved * RUPEE, monthly * RUPEE)
    return fund_result(inputs, today=TODAY)


def test_the_example_in_the_data_model() -> None:
    assert result(25_000, 6, 50_000, 5_000) == FundResult(
        target_paise=1_50_000 * RUPEE,
        coverage_tenths=20,
        still_needed_paise=1_00_000 * RUPEE,
        months_to_goal=20,
        goal=FundGoal.MONTH,
        goal_month=date(2028, 8, 1),
        status=FundStatus.BELOW_3_MONTHS,
    )


def test_a_part_month_counts_as_a_whole_one() -> None:
    assert result(10_000, 3, 0, 7_000).months_to_goal == 5  # 30,000 / 7,000 = 4.3


def test_coverage_is_rounded_down() -> None:
    # 5.99 months must not read "6.0 of 6 months covered" while the chip says otherwise.
    almost = result(10_000, 6, 59_999, 1)
    assert (almost.coverage_tenths, almost.status) == (59, FundStatus.BUILDING_WELL)


@pytest.mark.parametrize(
    ("saved", "status"),
    [
        (29_999, FundStatus.BELOW_3_MONTHS),
        (30_000, FundStatus.BUILDING_WELL),
        (59_999, FundStatus.BUILDING_WELL),
        (60_000, FundStatus.FULLY_COVERED),
        (90_000, FundStatus.FULLY_COVERED),
    ],
)
def test_status_follows_the_months_covered(saved: int, status: FundStatus) -> None:
    assert result(10_000, 6, saved, 0).status is status


def test_a_reached_goal_needs_nothing_more() -> None:
    reached = result(10_000, 3, 45_000, 0)
    assert (reached.still_needed_paise, reached.months_to_goal) == (0, 0)
    assert (reached.goal, reached.goal_month) == (FundGoal.REACHED, None)


def test_without_a_contribution_the_goal_is_never_reached() -> None:
    never = result(10_000, 6, 0, 0)
    assert (never.months_to_goal, never.goal, never.goal_month) == (None, FundGoal.NEVER, None)


def test_the_defaults_show_nothing_covered() -> None:
    # Nothing to cover is not a goal reached: the card shows "—", not "Reached".
    empty = result(0, 6, 0, 0)
    assert empty == FundResult(0, 0, 0, 0, FundGoal.NEVER, None, FundStatus.BELOW_3_MONTHS)
    savings_only = result(0, 6, 50_000, 0)
    assert (savings_only.coverage_tenths, savings_only.goal) == (0, FundGoal.NEVER)


def test_a_goal_too_far_away_has_no_month() -> None:
    far = fund_result(FundInputs(10**11, 12, 0, 1), today=TODAY)
    assert far.months_to_goal == 12 * 10**11
    assert (far.goal, far.goal_month) == (FundGoal.NEVER, None)


def test_the_goal_month_crosses_years() -> None:
    assert result(1_000, 3, 0, 1_000).goal_month == date(2027, 3, 1)
    assert result(1_000, 3, 2_000, 1_000).goal_month == date(2027, 1, 1)


@given(
    essentials=st.integers(min_value=0, max_value=10**10),
    months=st.sampled_from([3, 6, 9, 12]),
    saved=st.integers(min_value=0, max_value=10**11),
    monthly=st.integers(min_value=0, max_value=10**10),
)
def test_the_contributions_always_reach_the_target(
    essentials: int, months: int, saved: int, monthly: int
) -> None:
    out = fund_result(FundInputs(essentials, months, saved, monthly), today=TODAY)
    assert out.still_needed_paise == max(0, out.target_paise - saved)
    assert (out.goal is FundGoal.MONTH) == (out.goal_month is not None)
    if out.months_to_goal:
        assert saved + out.months_to_goal * monthly >= out.target_paise
        assert saved + (out.months_to_goal - 1) * monthly < out.target_paise
    if out.status is FundStatus.FULLY_COVERED:
        assert out.coverage_tenths >= months * 10


@pytest.mark.parametrize(
    ("today", "months"),
    [
        (date(2026, 12, 22), (date(2026, 9, 1), date(2026, 11, 30))),
        (date(2027, 2, 1), (date(2026, 11, 1), date(2027, 1, 31))),
        (date(2027, 3, 31), (date(2026, 12, 1), date(2027, 2, 28))),
    ],
)
def test_the_suggestion_uses_the_three_whole_months_before(
    today: date, months: tuple[date, date]
) -> None:
    assert last_full_months(today) == months


@pytest.mark.parametrize(
    ("spent", "suggested"),
    [
        (0, 0),
        (74_700, 25_000),  # 24,900 a month
        (75_750, 25_500),  # 25,250 rounds up
        (75_749, 25_000),
        (600, 0),  # 200 a month
        (900, 500),  # 300 a month
    ],
)
def test_the_suggestion_is_rounded_to_the_nearest_500(spent: int, suggested: int) -> None:
    assert suggest_essentials(spent * RUPEE) == suggested * RUPEE
