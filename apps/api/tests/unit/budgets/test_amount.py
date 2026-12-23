"""Budget amounts for a month, how far they are used, and which months can be shown."""

from datetime import date
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spendnice.core.dates import add_months, days_in_month, whole_months_before
from spendnice.core.limits import MAX_TRANSACTION_PAISE
from spendnice.modules.budgets.domain.amount import (
    Allocation,
    AverageWindow,
    BudgetPeriod,
    Usage,
    allocation,
    average_window,
    budget_for_month,
    earlier_month,
    later_month,
    month_problem,
    month_span,
    monthly_average,
    recent_months,
    usage,
)

TODAY = date(2026, 12, 23)
RUPEE = 100
amounts = st.integers(min_value=1, max_value=MAX_TRANSACTION_PAISE)
months = st.dates(min_value=date(2026, 9, 1), max_value=date(2100, 12, 31)).map(
    lambda day: day.replace(day=1)
)


def test_a_monthly_amount_is_the_months_budget() -> None:
    assert budget_for_month(40_000 * RUPEE, BudgetPeriod.MONTHLY, date(2027, 2, 1)) == 4_000_000


@pytest.mark.parametrize(
    ("month", "expected"),
    [
        # ₹10,000 a week: 31/7, 30/7 and 28/7 weeks.
        (date(2026, 12, 1), 44_285_71),  # 4,428,571.43 rounds down
        (date(2026, 11, 1), 42_857_14),  # 4,285,714.29
        (date(2027, 2, 1), 40_000_00),
    ],
)
def test_a_weekly_amount_counts_once_for_every_seven_days(month: date, expected: int) -> None:
    assert budget_for_month(10_000 * RUPEE, BudgetPeriod.WEEKLY, month) == expected


def test_a_weekly_amount_rounds_to_the_nearest_paise() -> None:
    for paise in range(1, 50):
        for month in (date(2026, 11, 1), date(2026, 12, 1), date(2027, 2, 1)):
            exact = Fraction(paise * days_in_month(month), 7)
            assert budget_for_month(paise, BudgetPeriod.WEEKLY, month) == int(
                exact + Fraction(1, 2)
            )


@given(amounts, months)
def test_a_weekly_budget_is_within_half_a_paise_of_exact(amount: int, month: date) -> None:
    exact = Fraction(amount * days_in_month(month), 7)
    assert abs(budget_for_month(amount, BudgetPeriod.WEEKLY, month) - exact) <= Fraction(1, 2)


def test_usage_under_budget() -> None:
    assert usage(40_000 * RUPEE, 30_000 * RUPEE) == Usage(
        budget_paise=4_000_000,
        spent_paise=3_000_000,
        left_paise=1_000_000,
        used_percent=75,
        is_over=False,
    )


def test_usage_over_budget() -> None:
    figures = usage(5_000 * RUPEE, 5_600 * RUPEE)
    assert (figures.left_paise, figures.used_percent, figures.is_over) == (-60_000, 112, True)


def test_exactly_the_budget_is_not_over() -> None:
    figures = usage(5_000 * RUPEE, 5_000 * RUPEE)
    assert (figures.left_paise, figures.used_percent, figures.is_over) == (0, 100, False)


def test_one_paise_over_is_over_though_it_rounds_to_100() -> None:
    figures = usage(5_000 * RUPEE, 5_000 * RUPEE + 1)
    assert (figures.used_percent, figures.is_over) == (100, True)


def test_the_percentage_rounds_half_up() -> None:
    assert usage(200, 1).used_percent == 1  # 0.5%
    assert usage(200, 3).used_percent == 2  # 1.5%


def test_a_budget_must_be_more_than_zero() -> None:
    with pytest.raises(ValueError, match="more than"):
        usage(0, 100)


@given(amounts, st.integers(min_value=0, max_value=10 * MAX_TRANSACTION_PAISE))
def test_usage_adds_up(budget: int, spent: int) -> None:
    figures = usage(budget, spent)
    assert figures.spent_paise + figures.left_paise == budget
    assert figures.is_over == (figures.left_paise < 0)
    assert abs(figures.used_percent - Fraction(100 * spent, budget)) <= Fraction(1, 2)


def test_allocation_leaves_the_rest_of_the_overall_budget() -> None:
    assert allocation(40_000 * RUPEE, [5_000 * RUPEE, 3_000 * RUPEE]) == Allocation(
        allocated_paise=800_000, remaining_paise=3_200_000, is_over_allocated=False
    )


def test_allocation_can_be_more_than_the_overall_budget() -> None:
    assert allocation(5_000 * RUPEE, [4_000 * RUPEE, 3_000 * RUPEE]) == Allocation(
        allocated_paise=700_000, remaining_paise=-200_000, is_over_allocated=True
    )


def test_allocation_without_an_overall_budget() -> None:
    assert allocation(None, [4_000 * RUPEE]) == Allocation(
        allocated_paise=400_000, remaining_paise=None, is_over_allocated=False
    )


@pytest.mark.parametrize(
    ("month", "problem"),
    [
        (date(2026, 12, 1), {}),
        (date(2026, 9, 1), {}),
        (date(2027, 1, 1), {"month": "Date can't be in the future."}),
        (date(2026, 8, 1), {"month": "Date is too far back."}),
    ],
)
def test_months_from_september_2026_to_this_one(month: date, problem: dict[str, str]) -> None:
    assert month_problem(month, today=TODAY) == problem


def test_this_month_runs_to_today() -> None:
    span = month_span(date(2026, 12, 1), today=TODAY)
    assert (span.date_from, span.date_to, span.is_partial) == (
        date(2026, 12, 1),
        TODAY,
        True,
    )


def test_an_earlier_month_is_whole() -> None:
    span = month_span(date(2026, 11, 1), today=TODAY)
    assert (span.date_to, span.is_partial) == (date(2026, 11, 30), False)


def test_the_last_day_of_a_month_is_not_partial() -> None:
    span = month_span(date(2026, 11, 1), today=date(2026, 11, 30))
    assert (span.date_to, span.is_partial) == (date(2026, 11, 30), False)


def test_the_arrows_stop_at_september_2026_and_this_month() -> None:
    assert earlier_month(date(2026, 10, 1)) == date(2026, 9, 1)
    assert earlier_month(date(2026, 9, 1)) is None
    assert later_month(date(2026, 11, 1), today=TODAY) == date(2026, 12, 1)
    assert later_month(date(2026, 12, 1), today=TODAY) is None
    assert earlier_month(date(2027, 1, 1)) == date(2026, 12, 1)


def test_recent_months_end_with_the_chosen_one() -> None:
    assert recent_months(date(2027, 6, 1)) == [add_months(date(2027, 1, 1), i) for i in range(6)]


def test_recent_months_start_no_earlier_than_september_2026() -> None:
    assert recent_months(date(2026, 11, 1)) == [
        date(2026, 9, 1),
        date(2026, 10, 1),
        date(2026, 11, 1),
    ]
    assert recent_months(date(2026, 9, 1)) == [date(2026, 9, 1)]


def test_the_average_uses_the_three_whole_months_before() -> None:
    assert average_window(date(2027, 3, 5)) == AverageWindow(
        date_from=date(2026, 12, 1), date_to=date(2027, 2, 28), months=3
    )


def test_the_average_uses_fewer_months_near_the_start() -> None:
    assert average_window(TODAY) == AverageWindow(
        date_from=date(2026, 9, 1), date_to=date(2026, 11, 30), months=3
    )
    assert average_window(date(2026, 10, 2)) == AverageWindow(
        date_from=date(2026, 9, 1), date_to=date(2026, 9, 30), months=1
    )
    assert average_window(date(2026, 9, 30)) is None


def test_a_monthly_average_is_to_the_nearest_rupee() -> None:
    assert monthly_average(10_000 * RUPEE, 3) == 3_333 * RUPEE
    assert monthly_average(150, 1) == 2 * RUPEE  # ₹1.50 rounds up
    assert monthly_average(0, 3) == 0


@pytest.mark.parametrize(
    ("day", "count", "expected"),
    [
        (date(2026, 12, 23), 3, (date(2026, 9, 1), date(2026, 11, 30))),
        (date(2027, 1, 1), 1, (date(2026, 12, 1), date(2026, 12, 31))),
        (date(2027, 3, 31), 2, (date(2027, 1, 1), date(2027, 2, 28))),
    ],
)
def test_whole_months_before(day: date, count: int, expected: tuple[date, date]) -> None:
    assert whole_months_before(day, count) == expected


@given(months, st.integers(min_value=-500, max_value=500))
def test_add_months_moves_whole_months(month: date, step: int) -> None:
    moved = add_months(month, step)
    assert moved.day == 1
    assert (moved.year * 12 + moved.month) - (month.year * 12 + month.month) == step
