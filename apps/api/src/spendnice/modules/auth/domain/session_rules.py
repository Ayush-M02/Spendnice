"""When a session is valid and when it ends."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from spendnice.core.limits import (
    SESSION_IDLE,
    SESSION_LIFETIME,
    SESSION_LIFETIME_UNREMEMBERED,
)

_TOUCH_INTERVAL = timedelta(minutes=1)


@dataclass(frozen=True, slots=True)
class SessionTimes:
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime


def session_lifetime(*, keep_signed_in: bool) -> timedelta:
    """Return how long a new session may last, however much it is used."""
    return SESSION_LIFETIME if keep_signed_in else SESSION_LIFETIME_UNREMEMBERED


def is_session_valid(times: SessionTimes, *, password_changed_at: datetime, now: datetime) -> bool:
    """Say whether a session may still be used."""
    return (
        now < times.expires_at
        and now < times.last_seen_at + SESSION_IDLE
        and times.created_at >= password_changed_at
    )


def needs_touch(last_seen_at: datetime, *, now: datetime) -> bool:
    """Say whether to record activity. At most once a minute, to save writes."""
    return now - last_seen_at >= _TOUCH_INTERVAL


def is_remembered(created_at: datetime, expires_at: datetime) -> bool:
    """Say whether "Keep me signed in" was ticked, which only the lifetime records."""
    return expires_at - created_at > SESSION_LIFETIME_UNREMEMBERED
