"""The timeframes of the Transactions page (ADR-013)."""

from datetime import date

import pytest

from spend_tracker.domain.periods import (
    Period,
    PeriodKind,
    clamp_period,
    comparison_period,
    custom_period,
    next_period,
    parse_day,
    parse_year,
    period_containing,
    period_label,
    period_params,
    previous_period,
    regular_merchant_window,
    requested_kind,
)

WEEK, MONTH, YEAR = PeriodKind.WEEK, PeriodKind.MONTH, PeriodKind.YEAR


@pytest.mark.parametrize(
    ("last_day", "first", "last"),
    [
        (date(2026, 11, 30), date(2025, 12, 1), date(2026, 11, 30)),
        (date(2026, 11, 15), date(2025, 12, 1), date(2026, 11, 30)),
        (date(2024, 2, 15), date(2023, 3, 1), date(2024, 2, 29)),  # a leap February
        (date(2025, 2, 1), date(2024, 3, 1), date(2025, 2, 28)),
        (date.min, date.min, date(1, 1, 31)),
        (date(1, 12, 5), date.min, date(1, 12, 31)),
        (date(2, 1, 5), date(1, 2, 1), date(2, 1, 31)),
        (date.max, date(9999, 1, 1), date.max),
    ],
)
def test_the_regular_merchant_window_is_twelve_whole_months(
    last_day: date, first: date, last: date
) -> None:
    assert regular_merchant_window(last_day) == (first, last)


@pytest.mark.parametrize(
    ("kind", "day", "first", "last"),
    [
        (WEEK, date(2026, 11, 1), date(2026, 10, 26), date(2026, 11, 1)),  # a Sunday
        (WEEK, date(2026, 11, 2), date(2026, 11, 2), date(2026, 11, 8)),  # a Monday
        (WEEK, date(2027, 1, 1), date(2026, 12, 28), date(2027, 1, 3)),  # across a year end
        (MONTH, date(2024, 2, 10), date(2024, 2, 1), date(2024, 2, 29)),
        (MONTH, date(2026, 2, 10), date(2026, 2, 1), date(2026, 2, 28)),
        (MONTH, date(2026, 12, 31), date(2026, 12, 1), date(2026, 12, 31)),
        (YEAR, date(2024, 6, 1), date(2024, 1, 1), date(2024, 12, 31)),
    ],
)
def test_the_period_containing_a_day(kind: PeriodKind, day: date, first: date, last: date) -> None:
    period = period_containing(kind, day)

    assert (period.kind, period.start, period.last) == (kind, first, last)


@pytest.mark.parametrize("kind", [PeriodKind.ALL, PeriodKind.CUSTOM])
def test_all_time_and_a_range_are_not_found_from_one_day(kind: PeriodKind) -> None:
    with pytest.raises(ValueError, match="not found from one day"):
        period_containing(kind, date(2026, 1, 1))


@pytest.mark.parametrize(
    ("kind", "day", "before", "after"),
    [
        (WEEK, date(2026, 12, 30), date(2026, 12, 21), date(2027, 1, 4)),
        (MONTH, date(2026, 1, 15), date(2025, 12, 1), date(2026, 2, 1)),
        (MONTH, date(2024, 3, 31), date(2024, 2, 1), date(2024, 4, 1)),
        (YEAR, date(2024, 2, 29), date(2023, 1, 1), date(2025, 1, 1)),
    ],
)
def test_the_previous_and_next_periods(
    kind: PeriodKind, day: date, before: date, after: date
) -> None:
    period = period_containing(kind, day)

    assert previous_period(period).start == before
    assert next_period(period).start == after


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-11-01", date(2026, 11, 1)),
        ("2024-02-29", date(2024, 2, 29)),
        ("9998-12-31", date(9998, 12, 31)),
        ("9999-12-31", None),
        ("0000-01-01", None),
        ("2026-02-29", None),
        ("20261101", None),
        ("2026-1-1", None),
        ("2026-W45-1", None),
        ("\u0662\u0660\u0662\u0666-11-01", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_day(text: str | None, expected: date | None) -> None:
    assert parse_day(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026", 2026),
        ("0001", 1),
        ("9998", 9998),
        ("9999", None),
        ("0000", None),
        ("26", None),
        ("20260", None),
        ("\u0662\u0660\u0662\u0666", None),
        ("banana", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_year(text: str | None, expected: int | None) -> None:
    assert parse_year(text) == expected


@pytest.mark.parametrize(
    ("month", "week", "year", "date_from", "date_to", "expected"),
    [
        (None, None, None, None, None, MONTH),
        ("2026-11", None, None, None, None, MONTH),
        ("all", None, None, None, None, PeriodKind.ALL),
        ("all", None, "2026", None, None, YEAR),
        ("all", "2026-11-02", "2026", None, None, WEEK),
        ("all", "2026-11-02", "2026", "", None, PeriodKind.CUSTOM),
        (None, None, None, None, "2026-11-02", PeriodKind.CUSTOM),
    ],
)
def test_which_timeframe_an_address_asks_for(
    month: str | None,
    week: str | None,
    year: str | None,
    date_from: str | None,
    date_to: str | None,
    expected: PeriodKind,
) -> None:
    assert requested_kind(month, week, year, date_from, date_to) is expected


def test_a_custom_period_includes_both_days() -> None:
    day = date(2026, 11, 4)

    period = custom_period(day, day)

    assert period is not None
    assert (period.start, period.last, period.end) == (day, day, date(2026, 11, 5))


@pytest.mark.parametrize(
    ("first", "last"),
    [(date(2026, 11, 4), date(2026, 11, 3)), (None, date(2026, 11, 3)), (date(2026, 11, 4), None)],
)
def test_a_reversed_or_half_given_range_is_no_period(first: date | None, last: date | None) -> None:
    assert custom_period(first, last) is None


@pytest.mark.parametrize(
    ("kind", "asked", "expected"),
    [
        (WEEK, date(2020, 1, 1), date(2026, 10, 26)),
        (WEEK, date(2030, 1, 1), date(2026, 11, 9)),
        (WEEK, date(2026, 11, 4), date(2026, 11, 2)),
        (YEAR, date(2020, 1, 1), date(2026, 1, 1)),
        (YEAR, date(2030, 1, 1), date(2026, 1, 1)),
    ],
)
def test_a_period_outside_the_data_is_clamped(
    kind: PeriodKind, asked: date, expected: date
) -> None:
    period = clamp_period(period_containing(kind, asked), date(2026, 10, 31), date(2026, 11, 10))

    assert period.start == expected


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        (period_containing(WEEK, date(2026, 11, 5)), (("week", "2026-11-02"),)),
        (period_containing(MONTH, date(2026, 11, 5)), (("month", "2026-11"),)),
        (period_containing(YEAR, date(2026, 11, 5)), (("year", "2026"),)),
        (
            Period(PeriodKind.CUSTOM, date(2026, 10, 31), date(2026, 11, 5)),
            (("from", "2026-10-31"), ("to", "2026-11-04")),
        ),
        (Period(PeriodKind.ALL, date(2026, 1, 1), date(2027, 1, 1)), (("month", "all"),)),
    ],
)
def test_the_address_parameters(period: Period, expected: tuple[tuple[str, str], ...]) -> None:
    assert period_params(period) == expected


@pytest.mark.parametrize(
    ("kind", "date_format", "expected"),
    [
        (WEEK, "DD/MM/YYYY", "26/10/2026 \u2013 01/11/2026"),
        (WEEK, "MM/DD/YYYY", "10/26/2026 \u2013 11/01/2026"),
        (WEEK, "YYYY-MM-DD", "2026-10-26 \u2013 2026-11-01"),
        (MONTH, "DD/MM/YYYY", "October 2026"),
        (YEAR, "DD/MM/YYYY", "2026"),
    ],
)
def test_the_label(kind: PeriodKind, date_format: str, expected: str) -> None:
    assert period_label(period_containing(kind, date(2026, 10, 27)), date_format) == expected


@pytest.mark.parametrize(
    ("kind", "start", "end", "expected_start"),
    [
        (WEEK, date(2026, 11, 9), date(2026, 11, 16), date(2026, 11, 2)),
        (MONTH, date(2027, 1, 1), date(2027, 2, 1), date(2026, 12, 1)),  # across a year end
        (MONTH, date(2028, 3, 1), date(2028, 4, 1), date(2028, 2, 1)),  # a leap February before
        (YEAR, date(2026, 1, 1), date(2027, 1, 1), date(2025, 1, 1)),
        (PeriodKind.CUSTOM, date(2026, 11, 1), date(2026, 11, 2), date(2026, 10, 31)),
        (PeriodKind.CUSTOM, date(2026, 11, 1), date(2026, 11, 11), date(2026, 10, 22)),
    ],
)
def test_the_comparison_period_ends_where_the_period_starts(
    kind: PeriodKind, start: date, end: date, expected_start: date
) -> None:
    found = comparison_period(Period(kind, start, end))

    assert found == Period(kind, expected_start, start)


@pytest.mark.parametrize(
    "period",
    [
        Period(PeriodKind.ALL, date(2026, 1, 1), date(2027, 1, 1)),
        Period(MONTH, date(1, 1, 1), date(1, 2, 1)),
        Period(YEAR, date(1, 1, 1), date(2, 1, 1)),
        Period(PeriodKind.CUSTOM, date(1, 1, 5), date(1, 1, 20)),
    ],
)
def test_there_is_no_comparison_for_all_time_or_before_year_one(period: Period) -> None:
    assert comparison_period(period) is None


def test_a_custom_period_has_no_label() -> None:
    period = Period(PeriodKind.CUSTOM, date(2026, 1, 1), date(2026, 1, 2))

    with pytest.raises(ValueError, match="no label"):
        period_label(period, "DD/MM/YYYY")
