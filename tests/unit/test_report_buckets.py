"""The bars of the Reporting chart: unit, days and labels (ADR-014)."""

from datetime import date, timedelta

import pytest

from spend_tracker.domain.periods import PeriodKind
from spend_tracker.domain.report_buckets import (
    BarUnit,
    Bucket,
    bar_labels,
    bar_unit,
    buckets,
    short_bar_labels,
)

FIRST = date(2024, 1, 15)
LAST = date(2026, 11, 15)


def _after(day: date) -> date:
    return day + timedelta(days=1)


@pytest.mark.parametrize(
    ("kind", "start", "last", "unit"),
    [
        (PeriodKind.WEEK, date(2026, 12, 28), date(2027, 1, 3), BarUnit.DAY),
        (PeriodKind.MONTH, date(2026, 11, 1), date(2026, 11, 30), BarUnit.DAY),
        (PeriodKind.YEAR, date(2026, 1, 1), date(2026, 12, 31), BarUnit.MONTH),
        # All time: by the calendar months touched, however few days the ends hold.
        (PeriodKind.ALL, date(2026, 11, 5), date(2026, 11, 5), BarUnit.MONTH),
        (PeriodKind.ALL, date(2024, 12, 31), date(2026, 11, 1), BarUnit.MONTH),  # 24 months
        (PeriodKind.ALL, date(2024, 11, 30), date(2026, 11, 1), BarUnit.YEAR),  # 25 months
        (PeriodKind.CUSTOM, date(2026, 10, 1), date(2026, 10, 31), BarUnit.DAY),  # 31 days
        (PeriodKind.CUSTOM, date(2026, 10, 1), date(2026, 11, 1), BarUnit.MONTH),  # 32 days
        (PeriodKind.CUSTOM, date(2024, 12, 1), date(2026, 11, 30), BarUnit.MONTH),  # 24 months
        (PeriodKind.CUSTOM, date(2024, 11, 30), date(2026, 11, 1), BarUnit.YEAR),  # 25 months
    ],
)
def test_the_unit_of_the_bars(kind: PeriodKind, start: date, last: date, unit: BarUnit) -> None:
    assert bar_unit(kind, start, _after(last)) is unit


def test_a_week_across_a_year_end_has_seven_days() -> None:
    unit, bars = buckets(PeriodKind.WEEK, date(2026, 12, 28), date(2027, 1, 4), FIRST, LAST)

    assert unit is BarUnit.DAY
    assert len(bars) == 7
    assert bars[3] == Bucket(date(2026, 12, 31), date(2027, 1, 1))
    assert bar_labels(PeriodKind.WEEK, unit, bars) == [
        "Mon 28",
        "Tue 29",
        "Wed 30",
        "Thu 31",
        "Fri 1",
        "Sat 2",
        "Sun 3",
    ]
    assert short_bar_labels(PeriodKind.WEEK, unit, bars)[:2] == ["M 28", "T 29"]


def test_february_in_a_leap_year_has_twenty_nine_days() -> None:
    unit, bars = buckets(PeriodKind.MONTH, date(2028, 2, 1), date(2028, 3, 1), FIRST, LAST)

    labels = bar_labels(PeriodKind.MONTH, unit, bars)
    assert labels == [str(day) for day in range(1, 30)]
    assert short_bar_labels(PeriodKind.MONTH, unit, bars) == labels


def test_a_year_has_twelve_months_named_without_the_year() -> None:
    unit, bars = buckets(PeriodKind.YEAR, date(2026, 1, 1), date(2027, 1, 1), FIRST, LAST)

    assert unit is BarUnit.MONTH
    assert bar_labels(PeriodKind.YEAR, unit, bars)[::11] == ["Jan", "Dec"]
    assert short_bar_labels(PeriodKind.YEAR, unit, bars)[:3] == ["J", "F", "M"]
    assert bars[-1] == Bucket(date(2026, 12, 1), date(2027, 1, 1))


def test_months_over_two_years_carry_the_year_and_the_end_bars_are_cut() -> None:
    unit, bars = buckets(PeriodKind.CUSTOM, date(2026, 11, 20), date(2027, 1, 11), FIRST, LAST)

    assert bars == [
        Bucket(date(2026, 11, 20), date(2026, 12, 1)),
        Bucket(date(2026, 12, 1), date(2027, 1, 1)),
        Bucket(date(2027, 1, 1), date(2027, 1, 11)),
    ]
    assert bar_labels(PeriodKind.CUSTOM, unit, bars) == ["Nov 2026", "Dec 2026", "Jan 2027"]


def test_a_short_custom_range_names_day_and_month() -> None:
    unit, bars = buckets(PeriodKind.CUSTOM, date(2026, 10, 31), date(2026, 11, 2), FIRST, LAST)

    assert bar_labels(PeriodKind.CUSTOM, unit, bars) == ["31 Oct", "1 Nov"]
    assert short_bar_labels(PeriodKind.CUSTOM, unit, bars) == ["31", "1"]


def test_all_time_yearly_bars_are_cut_to_the_data() -> None:
    unit, bars = buckets(PeriodKind.ALL, FIRST, _after(LAST), FIRST, LAST)

    assert [(bar.start, bar.end) for bar in bars] == [
        (FIRST, date(2025, 1, 1)),
        (date(2025, 1, 1), date(2026, 1, 1)),
        (date(2026, 1, 1), _after(LAST)),
    ]
    assert bar_labels(PeriodKind.ALL, unit, bars) == ["2024", "2025", "2026"]
    assert short_bar_labels(PeriodKind.ALL, unit, bars) == ["'24", "'25", "'26"]


@pytest.mark.parametrize(
    ("start", "end", "years"),
    [
        (date(2020, 1, 1), date(2031, 1, 1), [2024, 2025, 2026]),  # both ends trimmed
        (date(1, 1, 1), date(9999, 1, 1), [2024, 2025, 2026]),
        (date(2030, 1, 1), date(2035, 1, 1), []),  # wholly after the data
    ],
)
def test_yearly_bars_of_a_custom_range_outside_the_data_are_dropped(
    start: date, end: date, years: list[int]
) -> None:
    unit, bars = buckets(PeriodKind.CUSTOM, start, end, FIRST, LAST)

    assert unit is BarUnit.YEAR
    assert [bar.start.year for bar in bars] == years


def test_monthly_bars_outside_the_data_stay() -> None:
    _, bars = buckets(PeriodKind.CUSTOM, date(2030, 1, 1), date(2030, 4, 1), FIRST, LAST)

    assert len(bars) == 3
