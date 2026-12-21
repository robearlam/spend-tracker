"""Reason wording for flagged payments."""

import pytest

from spend_tracker.domain.anomalies import FlagReason, reason_summary, reason_text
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
