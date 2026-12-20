"""Formatting and parsing of the three date formats."""

from datetime import date

import pytest

from spend_tracker.domain.currencies import DATE_FORMATS
from spend_tracker.domain.dates import format_date, parse_date


@pytest.mark.parametrize(
    ("fmt", "expected"),
    [
        ("MM/DD/YYYY", "04/03/2026"),
        ("DD/MM/YYYY", "03/04/2026"),
        ("YYYY-MM-DD", "2026-04-03"),
    ],
)
def test_third_of_april_2026(fmt: str, expected: str) -> None:
    assert format_date(date(2026, 4, 3), fmt) == expected
    assert parse_date(expected, fmt) == date(2026, 4, 3)


@pytest.mark.parametrize("fmt", DATE_FORMATS)
@pytest.mark.parametrize("day", [date(2024, 2, 29), date(2026, 12, 31), date(2026, 1, 1)])
def test_round_trip(fmt: str, day: date) -> None:
    assert parse_date(format_date(day, fmt), fmt) == day


@pytest.mark.parametrize(
    ("text", "fmt"),
    [
        ("2026-04-03", "DD/MM/YYYY"),
        ("03/04/2026", "YYYY-MM-DD"),
        ("03-04-2026", "DD/MM/YYYY"),
        ("29/02/2026", "DD/MM/YYYY"),
        ("13/01/2026", "MM/DD/YYYY"),
        ("3/4/2026", "DD/MM/YYYY"),
        ("03/04/26", "DD/MM/YYYY"),
        ("", "DD/MM/YYYY"),
        ("aa/bb/cccc", "DD/MM/YYYY"),
        ("03/04/2026/1", "DD/MM/YYYY"),
    ],
)
def test_invalid_input_raises(text: str, fmt: str) -> None:
    with pytest.raises(ValueError, match=r"date|day|month"):
        parse_date(text, fmt)


def test_unknown_format_raises() -> None:
    with pytest.raises(ValueError, match="Unknown date format"):
        format_date(date(2026, 4, 3), "YY/MM/DD")
    with pytest.raises(ValueError, match="Unknown date format"):
        parse_date("26/04/03", "YY/MM/DD")
