"""The money, date and month filters templates use."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from spend_tracker.web.formatting import date as date_filter
from spend_tracker.web.formatting import day_heading, money, month_label, percent, time_utc
from spend_tracker.web.templating import templates


@pytest.mark.parametrize(
    ("amount_minor", "currency", "shown"),
    [
        (5500, "AUD", "$55.00"),
        (123456, "EUR", "€1,234.56"),
        (-1500, "AUD", "\u2212$15.00"),
        (0, "AUD", "$0.00"),
        (123456, "JPY", "¥1,235"),  # zero-decimal: whole units, stored amount unchanged
        (4999, "JPY", "¥50"),
    ],
)
def test_money_uses_the_currency_symbol_separators_and_decimals(
    amount_minor: int, currency: str, shown: str
) -> None:
    assert money(amount_minor, currency) == shown


@pytest.mark.parametrize(
    ("date_format", "shown"),
    [("DD/MM/YYYY", "04/03/2026"), ("MM/DD/YYYY", "03/04/2026"), ("YYYY-MM-DD", "2026-03-04")],
)
def test_date_follows_the_account_date_format(date_format: str, shown: str) -> None:
    assert date_filter(date(2026, 3, 4), date_format) == shown


@pytest.mark.parametrize(
    ("year_month", "label"),
    [("2026-11", "November 2026"), ("2026-01", "January 2026"), ("2025-12", "December 2025")],
)
def test_month_label_names_the_month(year_month: str, label: str) -> None:
    assert month_label(year_month) == label


@pytest.mark.parametrize(
    ("day", "heading"),
    [
        (date(2026, 11, 28), "Saturday 28 November"),
        (date(2026, 11, 15), "Sunday 15 November"),
        (date(2026, 11, 2), "Monday 2 November"),
        (date(2028, 2, 29), "Tuesday 29 February"),
    ],
)
def test_day_heading_names_the_weekday_day_and_month(day: date, heading: str) -> None:
    assert day_heading(day) == heading


@pytest.mark.parametrize(
    ("tenths", "shown"),
    [
        (247, "24.7%"),
        (73, "7.3%"),
        (5, "0.5%"),
        (0, "0.0%"),
        (1000, "100.0%"),
        (-333, "\u221233.3%"),
    ],
)
def test_percent_shows_tenths_with_one_decimal(tenths: int, shown: str) -> None:
    assert percent(tenths) == shown


@pytest.mark.parametrize(
    ("moment", "shown"),
    [
        (datetime(2026, 12, 1, 9, 0, tzinfo=UTC), "09:00 UTC"),
        (datetime(2026, 12, 1, 0, 5, tzinfo=UTC), "00:05 UTC"),
        (datetime(2026, 12, 1, 23, 59, 59, tzinfo=UTC), "23:59 UTC"),
        (datetime(2026, 12, 1, 9, 30, tzinfo=timezone(timedelta(hours=10))), "23:30 UTC"),
    ],
)
def test_time_utc_shows_the_time_of_day_in_utc(moment: datetime, shown: str) -> None:
    assert time_utc(moment) == shown


def test_the_filters_are_registered_on_the_template_environment() -> None:
    template = templates.env.from_string(
        "{{ 5500 | money('AUD') }} {{ day | date('YYYY-MM-DD') }} {{ '2026-11' | month_label }}"
        " {{ 247 | percent }} {{ moment | time_utc }}"
    )
    rendered = template.render(
        day=date(2026, 11, 3), moment=datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
    )
    assert rendered == "$55.00 2026-11-03 November 2026 24.7% 09:00 UTC"
