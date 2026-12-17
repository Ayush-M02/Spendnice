from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine
from hypothesis import given
from hypothesis import strategies as st

from spendnice.core.dates import (
    days_in_month,
    format_day_month,
    local_date,
    month_range,
    today_for,
    week_range,
)


@dataclass
class Person:
    timezone: str


def test_today_depends_on_where_the_user_lives() -> None:
    # 20:00 UTC on the 10th is already 01:30 on the 11th in India.
    with time_machine.travel(datetime(2026, 12, 10, 20, 0, tzinfo=UTC), tick=False):
        assert today_for(Person("Asia/Kolkata")) == date(2026, 12, 11)
        assert today_for(Person("America/New_York")) == date(2026, 12, 10)


def test_an_instant_falls_on_the_date_where_the_user_lives() -> None:
    instant = datetime(2026, 12, 10, 20, 0, tzinfo=UTC)
    assert local_date(instant, Person("Asia/Kolkata")) == date(2026, 12, 11)
    assert local_date(instant, Person("America/New_York")) == date(2026, 12, 10)


@pytest.mark.parametrize(
    ("day", "last"),
    [
        (date(2026, 9, 1), date(2026, 9, 30)),
        (date(2026, 12, 31), date(2026, 12, 31)),
        (date(2027, 2, 14), date(2027, 2, 28)),
        (date(2028, 2, 14), date(2028, 2, 29)),
    ],
)
def test_month_range_ends_on_the_last_day(day: date, last: date) -> None:
    assert month_range(day) == (day.replace(day=1), last)


@given(st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 1, 1)))
def test_ranges_contain_the_day(day: date) -> None:
    first, last = month_range(day)
    assert first <= day <= last
    assert (last - first).days + 1 == days_in_month(day)
    assert (last + timedelta(days=1)).day == 1
    monday, sunday = week_range(day)
    assert monday <= day <= sunday
    assert (monday.weekday(), sunday.weekday()) == (0, 6)


def test_week_can_span_two_months() -> None:
    assert week_range(date(2026, 10, 1)) == (date(2026, 9, 28), date(2026, 10, 4))


def test_formats_day_and_month() -> None:
    assert format_day_month(date(2026, 12, 1)) == "01 Dec"
