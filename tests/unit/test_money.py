"""Money formatting: integer hundredths in, display text out."""

import pytest

from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.money import format_money


@pytest.mark.parametrize(
    ("code", "amount_minor", "expected"),
    [
        ("AUD", 123456, "$1,234.56"),
        ("USD", 123456, "$1,234.56"),
        ("GBP", 123456, "£1,234.56"),
        ("EUR", 123456, "€1,234.56"),
        ("JPY", 123456, "¥1,235"),
        ("KRW", 123456, "₩1,235"),
        ("JPY", 150000, "¥1,500"),
        ("AUD", 5, "$0.05"),
        ("AUD", 100, "$1.00"),
        ("AUD", 99999999, "$999,999.99"),
        ("AUD", 123456789, "$1,234,567.89"),
        ("JPY", 123456789, "¥1,234,568"),
        ("AUD", -1500, "\u2212$15.00"),
        ("GBP", -123456, "\u2212£1,234.56"),
        ("JPY", -150000, "\u2212¥1,500"),
        ("AUD", 0, "$0.00"),
        ("JPY", 0, "¥0"),
        ("KRW", 0, "₩0"),
        ("JPY", 49, "¥0"),
        ("JPY", 50, "¥1"),
        ("JPY", -49, "¥0"),
        ("JPY", -50, "\u2212¥1"),
        ("CHF", 1234, "CHF 12.34"),
        ("SEK", 1234, "kr 12.34"),
        ("PLN", -1234, "\u2212zł 12.34"),
        ("SGD", 1234, "S$12.34"),
        ("BRL", 1234, "R$12.34"),
    ],
)
def test_format_money(code: str, amount_minor: int, expected: str) -> None:
    assert format_money(amount_minor, get_currency(code)) == expected
