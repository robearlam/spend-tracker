"""Reason wording for flagged payments."""

from datetime import date
from fractions import Fraction

import pytest

from spend_tracker.domain.anomalies import (
    FlagReason,
    add_months,
    has_history,
    is_new_merchant_over,
    is_unusual_amount,
    median,
    median_window_start,
    reason_summary,
    reason_text,
)
from spend_tracker.domain.currencies import get_currency

AUD = get_currency("AUD")


@pytest.mark.parametrize(
    ("code", "params", "currency", "expected"),
    [
        (FlagReason.UNCATEGORISED, {}, "AUD", "Couldn't categorise"),
        (
            FlagReason.UNUSUAL_AMOUNT,
            {"category": "Groceries", "multiple": 3},
            "AUD",
            "3\u00d7 your usual Groceries spend",
        ),
        (
            FlagReason.UNUSUAL_AMOUNT,
            {"category": "Home & Maintenance", "multiple": 4},
            "AUD",
            "4\u00d7 your usual Home & Maintenance spend",
        ),
        (
            FlagReason.NEW_MERCHANT,
            {"threshold_minor": 15000},
            "AUD",
            "First payment to this merchant, over $150",
        ),
        (
            FlagReason.NEW_MERCHANT,
            {"threshold_minor": 15000},
            "EUR",
            "First payment to this merchant, over \u20ac150",
        ),
        (
            FlagReason.NEW_MERCHANT,
            {"threshold_minor": 15000},
            "JPY",
            "First payment to this merchant, over \u00a5150",
        ),
        (
            FlagReason.NEW_MERCHANT,
            {"threshold_minor": 15050},
            "AUD",
            "First payment to this merchant, over $150.50",
        ),
        (
            FlagReason.PRICE_CHANGE,
            {"change_percent": 12},
            "AUD",
            "Recurring payment increased 12%",
        ),
        (
            FlagReason.PRICE_CHANGE,
            {"change_percent": -8},
            "AUD",
            "Recurring payment decreased 8%",
        ),
    ],
)
def test_reason_wording(
    code: FlagReason, params: dict[str, int | str], currency: str, expected: str
) -> None:
    assert reason_text(code, params, get_currency(currency)) == expected


def test_there_are_four_reason_codes() -> None:
    assert [str(code) for code in FlagReason] == [
        "uncategorised",
        "unusual_amount",
        "new_merchant",
        "price_change",
    ]


@pytest.mark.parametrize(
    ("code", "count", "expected"),
    [
        (FlagReason.UNCATEGORISED, 2, "2 couldn't be categorised"),
        (FlagReason.UNCATEGORISED, 1, "1 couldn't be categorised"),
        (FlagReason.UNUSUAL_AMOUNT, 2, "2 are much higher than usual for their category"),
        (FlagReason.UNUSUAL_AMOUNT, 1, "1 is much higher than usual for its category"),
        (FlagReason.NEW_MERCHANT, 3, "3 first payments to a merchant, over the usual limit"),
        (FlagReason.NEW_MERCHANT, 1, "1 first payment to a merchant, over the usual limit"),
        (FlagReason.PRICE_CHANGE, 1, "1 recurring payment changed in price"),
        (FlagReason.PRICE_CHANGE, 2, "2 recurring payments changed in price"),
    ],
)
def test_reason_summary_reads_correctly_for_one_and_many(
    code: FlagReason, count: int, expected: str
) -> None:
    assert reason_summary(code, count) == expected


@pytest.mark.parametrize(
    ("amounts", "expected"),
    [
        ([5], Fraction(5)),
        ([9, 1, 5], Fraction(5)),
        ([1, 2, 3, 10], Fraction(5, 2)),
        ([5000, 5001], Fraction(10001, 2)),
    ],
)
def test_median(amounts: list[int], expected: Fraction) -> None:
    assert median(amounts) == expected


def test_median_of_nothing_is_an_error() -> None:
    with pytest.raises(ValueError, match="no amounts"):
        median([])


@pytest.mark.parametrize(
    ("amount", "usual", "expected"),
    [
        (21000, Fraction(5000), True),
        (15000, Fraction(5000), False),
        (15001, Fraction(5000), True),
        (15001, Fraction(10001, 2), False),  # 3 x 5000.5 = 15001.5
        (15002, Fraction(10001, 2), True),
    ],
)
def test_unusual_amount(amount: int, usual: Fraction, expected: bool) -> None:
    assert is_unusual_amount(amount, usual) is expected


@pytest.mark.parametrize(
    ("amount", "is_first", "expected"),
    [
        (40000, True, True),
        (40000, False, False),
        (15000, True, False),
        (15001, True, True),
    ],
)
def test_new_merchant_over(amount: int, is_first: bool, expected: bool) -> None:
    assert is_new_merchant_over(amount, is_first) is expected


@pytest.mark.parametrize(
    ("earliest", "on_date", "expected"),
    [
        (date(2026, 11, 10), date(2027, 2, 10), True),
        (date(2026, 11, 10), date(2027, 2, 9), False),
        (date(2025, 12, 15), date(2026, 3, 15), True),
        (date(2025, 12, 15), date(2026, 3, 14), False),
        (date(2026, 5, 31), date(2026, 8, 31), True),
        (date(2026, 5, 31), date(2026, 8, 30), False),
        (date(2026, 11, 30), date(2027, 2, 28), True),
        (date(2026, 11, 30), date(2027, 2, 27), False),
        (date(2023, 11, 29), date(2024, 2, 29), True),  # leap year
        (date(2023, 11, 29), date(2024, 2, 28), False),
        (None, date(2026, 6, 1), False),
    ],
)
def test_has_history(earliest: date | None, on_date: date, expected: bool) -> None:
    assert has_history(earliest, on_date) is expected


@pytest.mark.parametrize(
    ("day", "months", "expected"),
    [
        (date(2026, 8, 31), -3, date(2026, 5, 31)),
        (date(2026, 5, 31), 1, date(2026, 6, 30)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2026, 1, 15), -1, date(2025, 12, 15)),
        (date(2026, 6, 10), -12, date(2025, 6, 10)),
    ],
)
def test_add_months_clamps_to_the_month_end(day: date, months: int, expected: date) -> None:
    assert add_months(day, months) == expected


def test_the_median_window_starts_twelve_months_back() -> None:
    assert median_window_start(date(2026, 6, 10)) == date(2025, 6, 10)
