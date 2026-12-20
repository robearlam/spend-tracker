"""The currency list and the date format each currency suggests."""

import pytest

from spend_tracker.domain.currencies import (
    CURRENCIES,
    DATE_FORMATS,
    DEFAULT_CURRENCY,
    currency_label,
    default_date_format,
    get_currency,
    is_currency,
)

PRD_CODES = [
    *("AUD", "USD", "EUR", "GBP", "NZD", "CAD", "JPY", "CNY", "KRW", "CHF"),
    *("SEK", "NOK", "DKK", "SGD", "HKD", "INR", "ZAR", "BRL", "MXN", "PLN"),
    *("CZK", "HUF", "THB", "MYR", "IDR", "PHP", "AED", "ILS", "TRY", "TWD"),
]


def test_there_are_thirty_currencies_in_the_prd_order() -> None:
    assert [currency.code for currency in CURRENCIES] == PRD_CODES
    assert len(set(PRD_CODES)) == 30


def test_only_yen_and_won_have_no_decimals() -> None:
    assert {c.code for c in CURRENCIES if c.decimals == 0} == {"JPY", "KRW"}
    assert all(c.decimals == 2 for c in CURRENCIES if c.code not in {"JPY", "KRW"})


def test_label_and_default() -> None:
    assert currency_label(get_currency("AUD")) == "AUD - Australian dollar"
    assert DEFAULT_CURRENCY == "AUD"
    assert is_currency("AUD")
    assert not is_currency("XXX")


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("USD", "MM/DD/YYYY"),
        ("JPY", "YYYY-MM-DD"),
        ("CNY", "YYYY-MM-DD"),
        ("KRW", "YYYY-MM-DD"),
        ("AUD", "DD/MM/YYYY"),
        ("GBP", "DD/MM/YYYY"),
        ("EUR", "DD/MM/YYYY"),
        ("NZD", "DD/MM/YYYY"),
        ("CAD", "DD/MM/YYYY"),
        ("TWD", "DD/MM/YYYY"),
    ],
)
def test_default_date_format(code: str, expected: str) -> None:
    assert default_date_format(code) == expected


def test_every_default_is_a_known_format() -> None:
    assert {default_date_format(c.code) for c in CURRENCIES} <= set(DATE_FORMATS)
