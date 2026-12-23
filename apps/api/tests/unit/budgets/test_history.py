"""Which saved budget each month uses."""

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from spendnice.modules.budgets.domain.amount import BudgetPeriod
from spendnice.modules.budgets.domain.history import (
    BudgetHistory,
    CategoryChange,
    OverallBudget,
    OverallChange,
    PeriodChange,
    categories_for_month,
    category_amount_for_month,
    category_period_for_month,
    current_categories,
    in_effect,
    overall_for_month,
)

M, W = BudgetPeriod.MONTHLY, BudgetPeriod.WEEKLY
SEP, OCT, NOV, DEC = (date(2026, month, 1) for month in (9, 10, 11, 12))
JAN = date(2027, 1, 1)


def overall(day: date, rupees: int, start: date, period: BudgetPeriod = M) -> OverallChange:
    return OverallChange(
        effective_on=day, amount_paise=rupees * 100, period=period, start_date=start
    )


def budget(rupees: int, period: BudgetPeriod = M) -> OverallBudget:
    return OverallBudget(amount_paise=rupees * 100, period=period)


def test_nothing_saved_means_no_budget() -> None:
    assert overall_for_month([], DEC) is None
    assert category_period_for_month([], DEC) is M
    assert category_amount_for_month([], DEC) is None


def test_a_change_covers_its_whole_month_and_leaves_earlier_ones() -> None:
    changes = [overall(date(2026, 10, 5), 30_000, OCT), overall(date(2026, 12, 20), 40_000, OCT)]
    assert overall_for_month(changes, NOV) == budget(30_000)
    # Saved on the 20th, it is December's budget from the 1st.
    assert overall_for_month(changes, DEC) == budget(40_000)
    assert overall_for_month(changes, OCT) == budget(30_000)


def test_the_last_change_in_a_month_wins() -> None:
    changes = [
        overall(date(2026, 11, 3), 30_000, NOV),
        overall(date(2026, 11, 28), 35_000, NOV, W),
        overall(date(2026, 12, 2), 40_000, NOV),
    ]
    assert overall_for_month(changes, NOV) == budget(35_000, W)


def test_an_earlier_start_date_takes_the_first_months_final_budget_back() -> None:
    # First saved on 05 Dec with a typo, fixed the next day, starting from 01 Oct.
    changes = [overall(date(2026, 12, 5), 3_000, OCT), overall(date(2026, 12, 6), 30_000, OCT)]
    assert overall_for_month(changes, OCT) == budget(30_000)
    assert overall_for_month(changes, NOV) == budget(30_000)
    assert overall_for_month(changes, SEP) is None


def test_a_month_that_ends_before_the_start_date_has_no_overall_budget() -> None:
    changes = [overall(date(2026, 12, 5), 30_000, date(2026, 11, 30))]
    assert overall_for_month(changes, OCT) is None
    assert overall_for_month(changes, NOV) == budget(30_000)


def test_a_start_date_later_this_month_still_counts_this_month() -> None:
    changes = [overall(date(2026, 12, 5), 30_000, date(2026, 12, 31))]
    assert overall_for_month(changes, DEC) == budget(30_000)
    assert overall_for_month(changes, NOV) is None


def test_a_future_start_date_leaves_this_month_without_a_budget() -> None:
    changes = [overall(date(2026, 12, 5), 30_000, JAN)]
    assert overall_for_month(changes, DEC) is None
    assert overall_for_month(changes, JAN) == budget(30_000)


def test_a_later_start_date_leaves_earlier_months_their_budget() -> None:
    changes = [
        overall(date(2026, 10, 5), 30_000, OCT),
        overall(date(2026, 12, 5), 30_000, DEC),
    ]
    assert overall_for_month(changes, NOV) == budget(30_000)


def test_a_planned_budget_waits_for_its_start_date() -> None:
    # ₹30,000 since October; on 28 Dec, ₹40,000 planned from January.
    changes = [
        overall(date(2026, 10, 5), 30_000, OCT),
        overall(date(2026, 12, 28), 40_000, JAN),
    ]
    assert [overall_for_month(changes, month) for month in (OCT, NOV, DEC, JAN)] == [
        budget(30_000),
        budget(30_000),
        budget(30_000),
        budget(40_000),
    ]


def test_a_start_date_corrected_the_next_day() -> None:
    changes = [
        overall(date(2026, 12, 5), 30_000, OCT),
        overall(date(2026, 12, 6), 30_000, NOV),
    ]
    assert overall_for_month(changes, OCT) is None
    assert overall_for_month(changes, NOV) == budget(30_000)
    assert overall_for_month(changes, DEC) == budget(30_000)


def test_the_category_period_is_monthly_before_its_first_change() -> None:
    changes = [PeriodChange(date(2027, 1, 10), W)]
    assert category_period_for_month(changes, DEC) is M
    assert category_period_for_month(changes, JAN) is W


def test_a_category_counts_only_from_the_month_it_was_added() -> None:
    changes = [CategoryChange(date(2026, 11, 20), 5_000_00)]
    assert category_amount_for_month(changes, OCT) is None
    assert category_amount_for_month(changes, NOV) == 5_000_00
    assert category_amount_for_month(changes, DEC) == 5_000_00


def test_removing_a_budget_keeps_it_in_earlier_months_and_it_can_come_back() -> None:
    changes = [
        CategoryChange(date(2026, 10, 2), 5_000_00),
        CategoryChange(date(2026, 11, 15), None),
        CategoryChange(date(2027, 1, 3), 6_000_00),
    ]
    assert category_amount_for_month(changes, OCT) == 5_000_00
    assert category_amount_for_month(changes, NOV) is None
    assert category_amount_for_month(changes, DEC) is None
    assert category_amount_for_month(changes, JAN) == 6_000_00


def test_the_months_categories_and_the_current_ones() -> None:
    history = BudgetHistory(
        overall=[],
        category_period=[],
        categories={
            "food": [CategoryChange(date(2026, 10, 2), 5_000_00)],
            "shop": [
                CategoryChange(date(2026, 10, 2), 2_000_00),
                CategoryChange(date(2026, 12, 2), None),
            ],
            "ent": [CategoryChange(date(2026, 12, 2), 1_000_00)],
        },
    )
    assert categories_for_month(history, NOV) == {"food": 5_000_00, "shop": 2_000_00}
    assert categories_for_month(history, DEC) == {"food": 5_000_00, "ent": 1_000_00}
    assert current_categories(history) == {"food": 5_000_00, "ent": 1_000_00}


@given(
    st.lists(st.dates(min_value=SEP, max_value=date(2028, 12, 31)), unique=True).map(sorted),
    st.dates(min_value=SEP, max_value=date(2028, 12, 31)),
)
def test_in_effect_is_the_latest_change_on_or_before_the_day(days: list[date], day: date) -> None:
    changes = [PeriodChange(d, M) for d in days]
    found = in_effect(changes, day)
    earlier = [d for d in days if d <= day]
    assert (found.effective_on if found else None) == (max(earlier) if earlier else None)
