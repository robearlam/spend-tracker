"""The edit rules: amount parsing, field validation and merchant aliases."""

from datetime import date

import pytest

from spend_tracker.domain.errors import InvalidTransactionError
from spend_tracker.domain.merchant import apply_alias, merchant_key
from spend_tracker.domain.money import parse_amount_minor
from spend_tracker.domain.transaction_edit import validate_edit
from spend_tracker.domain.transaction_type import TransactionType

TODAY = date(2026, 12, 1)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("45.35", 4535),
        ("45.3", 4530),
        ("45", 4500),
        ("1,234.5", 123450),
        ("1234", 123400),
        (" 0.05 ", 5),
        ("0", None),
        ("0.00", None),
        ("-5", None),
        ("abc", None),
        ("", None),
        ("1.234", None),
        ("$5.00", None),
        ("1,23.00", None),
        ("1e3", None),
        ("٣", None),
    ],
)
def test_parse_amount_minor(text: str, expected: int | None) -> None:
    assert parse_amount_minor(text) == expected


def _validate(
    date_text: str = "2026-11-01",
    amount: str = "45.35",
    kind: str = "purchase",
    merchant: str = "Hilltop Deli",
) -> object:
    return validate_edit(date_text, amount, kind, merchant, TODAY)


def test_a_valid_edit_is_returned_clean() -> None:
    edit = validate_edit("2026-10-30", "45.35", "refund", "  Hilltop   Deli ", TODAY)
    assert (edit.date, edit.amount_minor, edit.type, edit.merchant) == (
        date(2026, 10, 30),
        4535,
        TransactionType.REFUND,
        "Hilltop Deli",
    )


@pytest.mark.parametrize(
    ("overrides", "field", "message"),
    [
        ({"date_text": ""}, "date", "Enter a valid date"),
        ({"date_text": "30/10/2026"}, "date", "Enter a valid date"),
        ({"date_text": "2026-02-30"}, "date", "Enter a valid date"),
        ({"date_text": "1999-12-31"}, "date", "Date is out of range"),
        ({"date_text": "2000-01-01"}, None, ""),
        ({"date_text": "2027-12-02"}, None, ""),
        ({"date_text": "2027-12-03"}, "date", "Date is out of range"),
        ({"amount": "0"}, "amount", "Enter an amount greater than zero"),
        ({"amount": "-5"}, "amount", "Enter an amount greater than zero"),
        ({"amount": "abc"}, "amount", "Enter an amount greater than zero"),
        ({"amount": "1.234"}, "amount", "Enter an amount greater than zero"),
        ({"amount": "99999999999"}, "amount", "Amount is too large"),
        ({"amount": "9,999,999.99"}, None, ""),
        ({"kind": "gift"}, "type", "Choose a type"),
        ({"merchant": "   "}, "merchant", "Enter a merchant name"),
        ({"merchant": "x" * 256}, "merchant", "Merchant name must be 1 to 255 characters"),
        ({"merchant": "x" * 255}, None, ""),
    ],
)
def test_validation(overrides: dict[str, str], field: str | None, message: str) -> None:
    if field is None:
        _validate(**overrides)
        return
    with pytest.raises(InvalidTransactionError) as raised:
        _validate(**overrides)
    assert raised.value.field_errors == {field: message}


def test_every_wrong_field_is_reported_together() -> None:
    with pytest.raises(InvalidTransactionError) as raised:
        validate_edit("", "0", "", "", TODAY)
    assert set(raised.value.field_errors) == {"date", "amount", "type", "merchant"}


def test_aliases_ignore_case_and_repeated_spaces() -> None:
    aliases = {"EXAMPLE PROVIDORE": "Hilltop Deli"}
    assert merchant_key(" example   providore ") == "EXAMPLE PROVIDORE"
    assert apply_alias("Example Providore", aliases) == "Hilltop Deli"
    assert apply_alias("EXAMPLE  PROVIDORE", aliases) == "Hilltop Deli"
    assert apply_alias("EXAMPLE FRESHWAY", aliases) == "EXAMPLE FRESHWAY"
