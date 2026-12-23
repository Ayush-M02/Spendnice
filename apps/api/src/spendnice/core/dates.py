"""Calendar dates in the user's time zone. The only place that decides what "today" is."""

from calendar import monthrange
from datetime import UTC, date, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class HasTimezone(Protocol):
    """Anything that carries an IANA time zone name, such as a profile."""

    @property
    def timezone(self) -> str: ...


def utc_now() -> datetime:
    """Return the current instant as an aware UTC datetime."""
    return datetime.now(UTC)


def today_for(user: HasTimezone) -> date:
    """Return today's calendar date where the user lives."""
    return local_date(utc_now(), user)


def local_date(instant: datetime, user: HasTimezone) -> date:
    """Return the calendar date of an instant where the user lives."""
    return instant.astimezone(ZoneInfo(user.timezone)).date()


def days_in_month(day: date) -> int:
    """Return the number of days in the month containing `day`."""
    return monthrange(day.year, day.month)[1]


def month_range(day: date) -> tuple[date, date]:
    """Return the first and last day of the month containing `day`."""
    return day.replace(day=1), day.replace(day=days_in_month(day))


def week_range(day: date) -> tuple[date, date]:
    """Return the Monday and Sunday of the week containing `day`."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def format_date(day: date) -> str:
    """Format as `11 Dec 2026`, for files the API writes. Not locale dependent."""
    return f"{format_day_month(day)} {day.year}"


def format_day_month(day: date) -> str:
    """Format as `11 Dec`, for copy the API writes. Not locale dependent."""
    return f"{day.day:02d} {_MONTHS[day.month - 1]}"


def add_months(day: date, months: int) -> date:
    """Return the first day of the month `months` after (or before) the one containing `day`."""
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def whole_months_before(today: date, count: int) -> tuple[date, date]:
    """Return the first day of `count` whole months before this one, and the last day of the
    month before this one."""
    return add_months(today, -count), today.replace(day=1) - timedelta(days=1)
