"""Date rules of the statement reader: forms, order, two-digit years, missing years."""

from datetime import date

import pytest

from spend_tracker.domain.statement_reader import ReaderOptions, StatementPeriod, read_statement
from tests.support.documents import document

NOVEMBER = "Statement period 01 Nov 2026 to 30 Nov 2026"


def read_dates(line: str, date_format: str = "DD/MM/YYYY", *extra: str) -> list[date]:
    options = ReaderOptions(date_format=date_format, currency="AUD")
    result = read_statement(document(*extra, line), options)
    return [t.date for t in result.transactions]


@pytest.mark.parametrize(
    ("line", "date_format", "expected"),
    [
        ("03/04/2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("03/04/2026  EXAMPLE CAFE  5.50", "MM/DD/YYYY", date(2026, 3, 4)),
        ("03-04-26  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("03-04-26  EXAMPLE CAFE  5.50", "MM/DD/YYYY", date(2026, 3, 4)),
        ("03.04.2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("03.04.26  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("2026-04-03  EXAMPLE CAFE  5.50", "YYYY-MM-DD", date(2026, 4, 3)),
        ("2026/04/03  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("3/4/2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        # An impossible preferred order falls back to the other one.
        ("13/04/2026  EXAMPLE CAFE  5.50", "MM/DD/YYYY", date(2026, 4, 13)),
        ("04/13/2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 13)),
        ("29/02/2028  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2028, 2, 29)),
        ("03 Apr 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("03 April 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("3rd Apr 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("Apr 03 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("Apr 03, 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("05 Sept 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 9, 5)),
        ("05 SEP 2026  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 9, 5)),
        ("03 Apr  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("Apr 03  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
        ("03 Apr 0000  EXAMPLE CAFE  5.50", "DD/MM/YYYY", date(2026, 4, 3)),
    ],
)
def test_date_forms(line: str, date_format: str, expected: date) -> None:
    # A period lets the year-less forms resolve; forms with a year ignore it.
    assert read_dates(line, date_format, "Statement period 01 Mar 2026 to 30 Apr 2026") == [
        expected
    ]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("28 Dec  EXAMPLE SHOP  5.00", date(2026, 12, 28)),
        ("03 Jan  EXAMPLE SHOP  5.00", date(2027, 1, 3)),
        ("Dec 31  EXAMPLE SHOP  5.00", date(2026, 12, 31)),
        ("14 Jan  EXAMPLE SHOP  5.00", date(2027, 1, 14)),
    ],
)
def test_a_statement_spanning_a_year_end_resolves_each_missing_year(
    line: str, expected: date
) -> None:
    period = "Period: 15 Dec 2026 to 14 Jan 2027"
    assert read_dates(line, "DD/MM/YYYY", period) == [expected]


def test_a_date_just_outside_the_period_uses_the_nearest_year() -> None:
    assert read_dates("31 Oct  EXAMPLE SHOP  5.00", "DD/MM/YYYY", NOVEMBER) == [date(2026, 10, 31)]


def test_leap_day_without_a_year_needs_a_leap_year_in_range() -> None:
    period = "Statement period 01 Feb 2028 to 29 Feb 2028"
    assert read_dates("29 Feb  EXAMPLE SHOP  5.00", "DD/MM/YYYY", period) == [date(2028, 2, 29)]


@pytest.mark.parametrize(
    "line", ["03 Nov  EXAMPLE SHOP  5.00", "31/02/2026  EXAMPLE SHOP  5.00", "00/11/2026  X  5.00"]
)
def test_unresolvable_dates_make_the_line_unreadable(line: str) -> None:
    options = ReaderOptions(date_format="DD/MM/YYYY", currency="AUD")
    result = read_statement(document(line), options)
    assert result.transactions == []
    assert len(result.unreadable) == 1


def test_a_text_month_is_not_matched_inside_a_word() -> None:
    options = ReaderOptions(date_format="DD/MM/YYYY", currency="AUD")
    result = read_statement(document("12 Marketplace  5.00"), options)
    assert result.transactions == []
    assert result.unreadable == []


@pytest.mark.parametrize(
    ("text", "date_format", "expected"),
    [
        (
            "Statement period  01 Nov 2026 to 30 Nov 2026",
            "DD/MM/YYYY",
            StatementPeriod(date(2026, 11, 1), date(2026, 11, 30)),
        ),
        (
            "Period 15/12/2026 - 14/01/2027",
            "DD/MM/YYYY",
            StatementPeriod(date(2026, 12, 15), date(2027, 1, 14)),
        ),
        (
            "Period 12/15/2026 until 01/14/2027",
            "MM/DD/YYYY",
            StatementPeriod(date(2026, 12, 15), date(2027, 1, 14)),
        ),
        (
            "Period 2026-11-01 through 2026-11-30",
            "YYYY-MM-DD",
            StatementPeriod(date(2026, 11, 1), date(2026, 11, 30)),
        ),
        (
            "Period 30 Nov 2026 to 01 Nov 2026",
            "DD/MM/YYYY",
            StatementPeriod(date(2026, 11, 1), date(2026, 11, 30)),
        ),
        ("Period 01 Nov to 30 Nov", "DD/MM/YYYY", None),
        ("Due date 25 Nov 2026", "DD/MM/YYYY", None),
        ("Nothing here", "DD/MM/YYYY", None),
    ],
)
def test_statement_period(text: str, date_format: str, expected: StatementPeriod | None) -> None:
    options = ReaderOptions(date_format=date_format, currency="AUD")
    assert read_statement(document(text), options).period == expected


def test_the_first_period_in_the_document_wins() -> None:
    options = ReaderOptions(date_format="DD/MM/YYYY", currency="AUD")
    result = read_statement(
        document("Period 01 Nov 2026 to 30 Nov 2026", "Previous 01 Oct 2026 to 31 Oct 2026"),
        options,
    )
    assert result.period == StatementPeriod(date(2026, 11, 1), date(2026, 11, 30))
