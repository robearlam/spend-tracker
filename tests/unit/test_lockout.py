"""The lockout rule over failure times (pure domain)."""

from datetime import UTC, datetime, timedelta

import pytest

from spend_tracker.domain.lockout import is_locked, locked_until
from spend_tracker.domain.thresholds import (
    LOGIN_LOCKOUT_MINUTES,
    LOGIN_MAX_FAILURES,
    LOGIN_WINDOW_MINUTES,
)

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def test_the_constants_are_the_prds() -> None:
    assert (LOGIN_MAX_FAILURES, LOGIN_WINDOW_MINUTES, LOGIN_LOCKOUT_MINUTES) == (5, 15, 15)


def test_no_failures_never_locks() -> None:
    assert locked_until([]) is None
    assert not is_locked([], T0)


def test_four_failures_do_not_lock() -> None:
    assert locked_until([at(0)] * 4) is None


def test_the_fifth_failure_locks_for_fifteen_minutes_from_it() -> None:
    failures = [at(0), at(1), at(2), at(3), at(4)]
    assert locked_until(failures) == at(19)
    assert is_locked(failures, at(18.9))
    assert not is_locked(failures, at(19))


def test_failures_spread_over_more_than_the_window_do_not_lock() -> None:
    failures = [at(0), at(4), at(8), at(12), at(15)]  # the first has left the window
    assert locked_until(failures) is None


def test_the_lock_outlives_the_first_failure_leaving_the_window() -> None:
    failures = [at(0), at(5), at(10), at(12), at(14)]
    assert is_locked(failures, at(16))  # at(0) is out of the window, the lock still holds
    assert not is_locked(failures, at(29))


def test_failures_that_caused_a_lock_do_not_count_towards_the_next_one() -> None:
    failures = [at(0)] * 5 + [at(15)]  # one new failure after the lock ends
    assert not is_locked(failures, at(15.1))


def test_five_new_failures_after_a_lock_lock_again() -> None:
    failures = [at(0)] * 5 + [at(16)] * 5
    assert locked_until(failures) == at(31)


@pytest.mark.parametrize("order", [1, -1])
def test_the_order_of_the_input_does_not_matter(order: int) -> None:
    failures = [at(0), at(1), at(2), at(3), at(4)][::order]
    assert locked_until(failures) == at(19)
