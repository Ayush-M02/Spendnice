"""Which days a period covers and what it is compared with."""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spendnice.core.errors import FieldMessage
from spendnice.modules.wallet.domain.period import (
    DateRange,
    PeriodChoice,
    PeriodMode,
    period_problem,
    previous_range,
    resolve_period,
)

MONTH, WEEK, CUSTOM = PeriodMode.MONTH, PeriodMode.WEEK, PeriodMode.CUSTOM
TODAY = date(2026, 12, 9)  # a Wednesday


def resolve(choice: PeriodChoice, today: date = TODAY) -> tuple[DateRange, DateRange]:
    """Return the period's days and the days it is compared with."""
    assert period_problem(choice, today=today) == {}
    period = resolve_period(choice, today=today)
    return DateRange(period.date_from, period.date_to), previous_range(period)


def test_a_month_so_far_is_compared_with_the_same_days_of_the_month_before() -> None:
    assert resolve(PeriodChoice(MONTH)) == (
        DateRange(date(2026, 12, 1), date(2026, 12, 9)),
        DateRange(date(2026, 11, 1), date(2026, 11, 9)),
    )


def test_a_finished_month_is_compared_with_the_whole_month_before() -> None:
    # November has 30 days, October 31.
    assert resolve(PeriodChoice(MONTH, month=date(2026, 11, 1))) == (
        DateRange(date(2026, 11, 1), date(2026, 11, 30)),
        DateRange(date(2026, 10, 1), date(2026, 10, 31)),
    )


def test_the_last_day_of_a_month_finishes_it() -> None:
    today = date(2026, 11, 30)
    assert resolve_period(PeriodChoice(MONTH), today=today).is_partial is False
    assert resolve(PeriodChoice(MONTH), today)[1].date_to == date(2026, 10, 31)


def test_days_a_shorter_month_does_not_have_are_left_out() -> None:
    today = date(2027, 3, 30)
    assert resolve(PeriodChoice(MONTH), today)[1] == DateRange(date(2027, 2, 1), date(2027, 2, 28))


def test_january_is_compared_with_december() -> None:
    today = date(2027, 1, 5)
    assert resolve(PeriodChoice(MONTH), today)[1] == DateRange(date(2026, 12, 1), date(2026, 12, 5))


def test_a_week_so_far_is_compared_with_the_same_weekdays() -> None:
    assert resolve(PeriodChoice(WEEK)) == (
        DateRange(date(2026, 12, 7), date(2026, 12, 9)),
        DateRange(date(2026, 11, 30), date(2026, 12, 2)),
    )


def test_any_day_picks_its_whole_week() -> None:
    assert resolve(PeriodChoice(WEEK, date_from=date(2026, 12, 3))) == (
        DateRange(date(2026, 11, 30), date(2026, 12, 6)),
        DateRange(date(2026, 11, 23), date(2026, 11, 29)),
    )


def test_a_custom_period_is_compared_with_as_many_days_just_before() -> None:
    choice = PeriodChoice(CUSTOM, date_from=date(2026, 11, 12), date_to=date(2026, 11, 14))
    assert resolve(choice) == (
        DateRange(date(2026, 11, 12), date(2026, 11, 14)),
        DateRange(date(2026, 11, 9), date(2026, 11, 11)),
    )


@pytest.mark.parametrize(
    ("choice", "earlier", "later"),
    [
        (PeriodChoice(MONTH), date(2026, 11, 1), None),
        (PeriodChoice(MONTH, month=date(2026, 11, 1)), date(2026, 10, 1), date(2026, 12, 1)),
        (PeriodChoice(MONTH, month=date(2026, 9, 1)), None, date(2026, 10, 1)),
        (PeriodChoice(WEEK), date(2026, 11, 30), None),
        # The week that contains 01 Sep starts in August.
        (PeriodChoice(WEEK, date_from=date(2026, 9, 7)), date(2026, 8, 31), date(2026, 9, 14)),
        (PeriodChoice(WEEK, date_from=date(2026, 8, 31)), None, date(2026, 9, 7)),
        (PeriodChoice(CUSTOM, date_from=TODAY, date_to=TODAY), None, None),
    ],
)
def test_arrows_stop_at_the_present_and_at_the_earliest_date(
    choice: PeriodChoice, earlier: date | None, later: date | None
) -> None:
    period = resolve_period(choice, today=TODAY)
    assert (period.earlier_from, period.later_from) == (earlier, later)


def custom(date_from: date | None, date_to: date | None) -> PeriodChoice:
    return PeriodChoice(CUSTOM, date_from=date_from, date_to=date_to)


@pytest.mark.parametrize(
    ("choice", "problems"),
    [
        (PeriodChoice(MONTH, month=date(2027, 1, 1)), {"m": FieldMessage.DATE_IN_FUTURE}),
        (PeriodChoice(MONTH, month=date(2026, 8, 1)), {"m": FieldMessage.DATE_TOO_EARLY}),
        (PeriodChoice(WEEK, date_from=date(2026, 12, 14)), {"from": FieldMessage.DATE_IN_FUTURE}),
        (PeriodChoice(WEEK, date_from=date.max), {"from": FieldMessage.DATE_IN_FUTURE}),
        (PeriodChoice(WEEK, date_from=date(2026, 8, 30)), {"from": FieldMessage.DATE_TOO_EARLY}),
        (PeriodChoice(WEEK, date_from=date.min), {"from": FieldMessage.DATE_TOO_EARLY}),
        (custom(None, None), {"from": FieldMessage.DATE_MISSING, "to": FieldMessage.DATE_MISSING}),
        (custom(date(2026, 8, 31), TODAY), {"from": FieldMessage.DATE_TOO_EARLY}),
        (custom(TODAY, TODAY + timedelta(days=1)), {"to": FieldMessage.DATE_IN_FUTURE}),
        (custom(TODAY, date(2026, 12, 1)), {"from": FieldMessage.DATE_RANGE_REVERSED}),
    ],
)
def test_refuses_periods_outside_the_allowed_dates(
    choice: PeriodChoice, problems: dict[str, str]
) -> None:
    assert period_problem(choice, today=TODAY) == problems


@given(
    mode=st.sampled_from([MONTH, WEEK]),
    today=st.dates(min_value=date(2026, 9, 1), max_value=date(2100, 1, 1)),
    data=st.data(),
)
def test_months_and_weeks_hold_together(mode: PeriodMode, today: date, data: st.DataObject) -> None:
    day = data.draw(st.dates(min_value=date(2026, 9, 1), max_value=today))
    choice = PeriodChoice(mode, month=day, date_from=day)
    assert period_problem(choice, today=today) == {}
    period = resolve_period(choice, today=today)
    earlier = previous_range(period)
    assert period.date_from <= day <= period.date_to <= today
    assert earlier.date_from <= earlier.date_to < period.date_from
    if period.is_partial:
        # Never more days than the period has had so far.
        assert earlier.date_to - earlier.date_from <= period.date_to - period.date_from
        assert period.later_from is None
    # Every arrow leads to a period that is allowed.
    for target in filter(None, (period.earlier_from, period.later_from)):
        assert period_problem(PeriodChoice(mode, month=target, date_from=target), today=today) == {}
