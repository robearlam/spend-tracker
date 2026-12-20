"""The login lockout rule: pure, over the times of the recorded failures."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from spend_tracker.domain.thresholds import (
    LOGIN_LOCKOUT_MINUTES,
    LOGIN_MAX_FAILURES,
    LOGIN_WINDOW_MINUTES,
)

WINDOW = timedelta(minutes=LOGIN_WINDOW_MINUTES)
LOCKOUT = timedelta(minutes=LOGIN_LOCKOUT_MINUTES)

# Failures older than this can no longer affect whether login is locked.
RETENTION = WINDOW + LOCKOUT


def locked_until(failures: Iterable[datetime]) -> datetime | None:
    """When the latest lock ends, or None when no failure has locked login.

    Failures are replayed in order. The fifth failure inside a 15 minute window locks login until
    15 minutes after it; the failures that caused a lock are then spent, so a lock never carries
    over into the next one. Attempts made while locked are never recorded, so none can extend it.
    """
    recent: list[datetime] = []
    lock_end: datetime | None = None
    for failed_at in sorted(failures):
        recent = [earlier for earlier in recent if failed_at - earlier < WINDOW]
        recent.append(failed_at)
        if len(recent) >= LOGIN_MAX_FAILURES:
            lock_end = failed_at + LOCKOUT
            recent = []
    return lock_end


def is_locked(failures: Iterable[datetime], now: datetime) -> bool:
    end = locked_until(failures)
    return end is not None and now < end
