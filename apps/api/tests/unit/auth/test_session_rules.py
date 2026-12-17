from datetime import UTC, datetime, timedelta

import pytest

from spendnice.modules.auth.domain.session_rules import (
    SessionTimes,
    is_session_valid,
    needs_touch,
    session_lifetime,
)

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
SECOND = timedelta(seconds=1)


def times(*, last_seen: timedelta = timedelta(0), lifetime: timedelta) -> SessionTimes:
    return SessionTimes(START, START + last_seen, START + lifetime)


def valid(session: SessionTimes, after: timedelta, *, changed: datetime = START) -> bool:
    return is_session_valid(session, password_changed_at=changed, now=START + after)


def test_remembered_sessions_last_longer() -> None:
    assert session_lifetime(keep_signed_in=True) == timedelta(days=30)
    assert session_lifetime(keep_signed_in=False) == timedelta(hours=24)


def test_ends_after_a_week_unused() -> None:
    session = times(lifetime=timedelta(days=30))
    assert valid(session, timedelta(days=7) - SECOND)
    assert not valid(session, timedelta(days=7))


@pytest.mark.parametrize("lifetime", [timedelta(days=30), timedelta(hours=24)])
def test_ends_at_its_lifetime_however_much_it_is_used(lifetime: timedelta) -> None:
    session = times(last_seen=lifetime - SECOND, lifetime=lifetime)
    assert valid(session, lifetime - SECOND)
    assert not valid(session, lifetime)


def test_ends_when_the_password_changes() -> None:
    session = times(lifetime=timedelta(days=30))
    assert not valid(session, timedelta(hours=1), changed=START + SECOND)


def test_records_activity_once_a_minute() -> None:
    assert not needs_touch(START, now=START + timedelta(seconds=59))
    assert needs_touch(START, now=START + timedelta(seconds=60))
