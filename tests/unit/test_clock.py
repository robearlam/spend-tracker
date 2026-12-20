"""The clock port: the real clock is timezone-aware UTC, the fake moves on demand."""

from datetime import UTC, date, datetime, timedelta

from spend_tracker.services.clock import SystemClock
from tests.fakes.clock import FakeClock


def test_system_clock_is_timezone_aware_utc() -> None:
    now = SystemClock().now()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_fake_clock_only_moves_when_advanced() -> None:
    clock = FakeClock(now=datetime(2026, 11, 30, 23, 0, tzinfo=UTC))
    assert clock.today() == date(2026, 11, 30)
    clock.advance(timedelta(hours=2))
    assert clock.today() == date(2026, 12, 1)
