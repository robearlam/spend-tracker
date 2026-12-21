"""The money, date and month filters templates use."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from spend_tracker.web.formatting import (
    compact_money,
    day_heading,
    insight_text,
    money,
    month_label,
    percent,
    time_utc,
)
from spend_tracker.web.formatting import date as date_filter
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


@pytest.mark.parametrize(
    ("amount_minor", "currency", "shown"),
    [
        (108000, "AUD", "$1,080"),
        (9000, "AUD", "$90"),
        (63000, "AUD", "$630"),
        (37176, "AUD", "$371.76"),
        (4218, "GBP", "£42.18"),
        (5000, "GBP", "£50"),
        (123456, "JPY", "¥1,235"),
        (-108000, "AUD", "\u2212$1,080"),
        (-37176, "AUD", "\u2212$371.76"),
        (0, "AUD", "$0"),
    ],
)
def test_compact_money_drops_cents_only_from_whole_amounts(
    amount_minor: int, currency: str, shown: str
) -> None:
    assert compact_money(amount_minor, currency) == shown


def test_insight_text_fills_full_and_compact_amounts() -> None:
    text = "Paid {a} and {b:compact} and {c:compact}"
    assert insight_text(text, {"a": 4218, "b": 9000, "c": 37176}, "AUD") == (
        "Paid $42.18 and $90 and $371.76"
    )


def test_insight_text_takes_the_amounts_as_pairs() -> None:
    assert insight_text("{x}", (("x", 500),), "GBP") == "£5.00"


@pytest.mark.parametrize(
    "text",
    ["Nothing to fill", "{unknown}", "stray { brace", "{x.real}", "{x[0]}", "{x:bogus}", "{}"],
)
def test_insight_text_leaves_unfillable_text_unchanged(text: str) -> None:
    assert insight_text(text, {"x": 100}, "AUD") == text


def test_the_insight_filters_are_registered() -> None:
    template = templates.env.from_string(
        "{{ 108000 | compact_money('AUD') }} {{ 'Paid {x}' | insight_text(pairs, 'AUD') }}"
    )
    assert template.render(pairs=(("x", 4218),)) == "$1,080 Paid $42.18"


def test_the_filters_are_registered_on_the_template_environment() -> None:
    template = templates.env.from_string(
        "{{ 5500 | money('AUD') }} {{ day | date('YYYY-MM-DD') }} {{ '2026-11' | month_label }}"
        " {{ 247 | percent }} {{ moment | time_utc }}"
    )
    rendered = template.render(
        day=date(2026, 11, 3), moment=datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
    )
    assert rendered == "$55.00 2026-11-03 November 2026 24.7% 09:00 UTC"
