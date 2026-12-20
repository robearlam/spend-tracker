"""Month strings, month ranges and day grouping."""

from datetime import date

import pytest

from spend_tracker.domain.months import (
    clamp_month,
    day_groups,
    month_bounds,
    month_of,
    months_between,
    parse_month,
    shift_month,
    short_month_name,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-11", "2026-11"),
        ("2026-01", "2026-01"),
        ("2026-12", "2026-12"),
        ("2026-00", None),
        ("2026-13", None),
        ("2026-1", None),
        ("26-11", None),
        ("2026/11", None),
        ("2026-11-01", None),
        ("abcd-ef", None),
        ("\uff10\uff12\uff10\uff12-11", None),  # full-width digits are not a year
        ("0000-05", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_month_accepts_only_year_dash_month(text: str | None, expected: str | None) -> None:
    assert parse_month(text) == expected


@pytest.mark.parametrize(
    ("day", "month"),
    [
        (date(2026, 12, 31), "2026-12"),
        (date(2027, 1, 1), "2027-01"),
        (date(2028, 2, 29), "2028-02"),
        (date(2027, 2, 28), "2027-02"),
    ],
)
def test_month_of_names_the_calendar_month(day: date, month: str) -> None:
    assert month_of(day) == month


@pytest.mark.parametrize(
    ("month", "first", "after"),
    [
        ("2026-11", date(2026, 11, 1), date(2026, 12, 1)),
        ("2026-12", date(2026, 12, 1), date(2027, 1, 1)),
        ("2028-02", date(2028, 2, 1), date(2028, 3, 1)),
        ("2027-02", date(2027, 2, 1), date(2027, 3, 1)),
    ],
)
def test_month_bounds_end_on_the_first_of_the_next_month(
    month: str, first: date, after: date
) -> None:
    assert month_bounds(month) == (first, after)


def test_a_leap_day_is_inside_its_month_and_the_last_day_of_the_year_too() -> None:
    first, after = month_bounds("2028-02")
    assert first <= date(2028, 2, 29) < after
    first, after = month_bounds("2026-12")
    assert first <= date(2026, 12, 31) < after
    assert not first <= date(2027, 1, 1) < after


def test_a_leap_day_is_not_in_a_non_leap_february() -> None:
    first, after = month_bounds("2027-02")
    assert (after - first).days == 28


@pytest.mark.parametrize(
    ("month", "delta", "expected"),
    [
        ("2026-11", 1, "2026-12"),
        ("2026-12", 1, "2027-01"),
        ("2027-01", -1, "2026-12"),
        ("2026-11", 0, "2026-11"),
        ("2026-03", -14, "2025-01"),
        ("2026-03", 22, "2028-01"),
    ],
)
def test_shift_month_crosses_year_boundaries(month: str, delta: int, expected: str) -> None:
    assert shift_month(month, delta) == expected


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        ("2026-10", "2026-10"),  # in range
        ("2026-09", "2026-09"),  # the first month
        ("2026-11", "2026-11"),  # the last month
        ("2026-08", "2026-11"),  # before the first
        ("2026-12", "2026-11"),  # after the last
        ("2026-13", "2026-11"),  # malformed
        ("all", "2026-11"),
        ("", "2026-11"),
        (None, "2026-11"),
    ],
)
def test_clamp_month_falls_back_to_the_latest_month(requested: str | None, expected: str) -> None:
    assert clamp_month(requested, date(2026, 9, 14), date(2026, 11, 28)) == expected


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ("2026-11", "2026-11", ["2026-11"]),
        ("2026-11", "2027-02", ["2026-11", "2026-12", "2027-01", "2027-02"]),
        ("2026-11", "2026-10", []),
    ],
)
def test_months_between_is_inclusive_and_crosses_year_ends(
    start: str, end: str, expected: list[str]
) -> None:
    assert months_between(start, end) == expected


@pytest.mark.parametrize(
    ("month", "name"), [("2026-01", "Jan"), ("2026-11", "Nov"), ("2026-12", "Dec")]
)
def test_short_month_name(month: str, name: str) -> None:
    assert short_month_name(month) == name


def test_day_groups_join_consecutive_rows_of_one_day_in_order() -> None:
    days = [date(2026, 11, 28), date(2026, 11, 27), date(2026, 11, 27), date(2026, 11, 20)]
    grouped = day_groups(enumerate(days), key=lambda pair: pair[1])
    assert [(day, [index for index, _ in rows]) for day, rows in grouped] == [
        (date(2026, 11, 28), [0]),
        (date(2026, 11, 27), [1, 2]),
        (date(2026, 11, 20), [3]),
    ]


def test_day_groups_of_nothing_is_empty() -> None:
    assert day_groups([], key=lambda day: day) == []
