"""The money, date and month filters templates use."""

from datetime import date

import pytest

from spend_tracker.web.formatting import date as date_filter
from spend_tracker.web.formatting import money, month_label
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


def test_the_filters_are_registered_on_the_template_environment() -> None:
    template = templates.env.from_string(
        "{{ 5500 | money('AUD') }} {{ day | date('YYYY-MM-DD') }} {{ '2026-11' | month_label }}"
    )
    assert template.render(day=date(2026, 11, 3)) == "$55.00 2026-11-03 November 2026"
