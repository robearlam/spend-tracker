"""The rules for editing a transaction's date, amount, type and merchant (PRD Feature 8)."""

import datetime as dt
import re
from dataclasses import dataclass

from spend_tracker.domain.errors import InvalidTransactionError
from spend_tracker.domain.money import parse_amount_minor
from spend_tracker.domain.thresholds import (
    MAX_AMOUNT_MINOR,
    MERCHANT_NAME_MAX_LENGTH,
    TRANSACTION_DATE_FUTURE_DAYS,
    TRANSACTION_DATE_MIN,
)
from spend_tracker.domain.transaction_type import TransactionType

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.ASCII)


@dataclass(frozen=True, slots=True)
class ValidatedEdit:
    """Checked values, ready to be stored."""

    date: dt.date
    amount_minor: int
    type: TransactionType
    merchant: str


def _parse_date(text: str, today: dt.date) -> tuple[dt.date | None, str]:
    value = text.strip()
    if _ISO_DATE.match(value) is None:
        return None, "Enter a valid date"
    try:
        parsed = dt.date.fromisoformat(value)
    except ValueError:
        return None, "Enter a valid date"
    if parsed < TRANSACTION_DATE_MIN or parsed > today + dt.timedelta(
        days=TRANSACTION_DATE_FUTURE_DAYS
    ):
        return None, "Date is out of range"
    return parsed, ""


def validate_edit(
    date_text: str, amount_text: str, type_text: str, merchant_text: str, today: dt.date
) -> ValidatedEdit:
    """Check what the edit form sent. Every wrong field is reported together.

    The date is ISO (``2026-11-01``) from the earliest allowed date to a year after ``today``; the
    amount is a positive number of major units; the merchant has 1 to 255 characters once repeated
    spaces are collapsed. Raises ``InvalidTransactionError`` (keys ``date``, ``amount``, ``type``,
    ``merchant``).
    """
    errors: dict[str, str] = {}

    parsed_date, message = _parse_date(date_text, today)
    if parsed_date is None:
        errors["date"] = message

    amount_minor = parse_amount_minor(amount_text)
    if amount_minor is None:
        errors["amount"] = "Enter an amount greater than zero"
    elif amount_minor > MAX_AMOUNT_MINOR:
        errors["amount"] = "Amount is too large"

    kind = next((t for t in TransactionType if t == type_text.strip()), None)
    if kind is None:
        errors["type"] = "Choose a type"

    merchant = " ".join(merchant_text.split())
    if not merchant:
        errors["merchant"] = "Enter a merchant name"
    elif len(merchant) > MERCHANT_NAME_MAX_LENGTH:
        errors["merchant"] = f"Merchant name must be 1 to {MERCHANT_NAME_MAX_LENGTH} characters"

    if errors or parsed_date is None or amount_minor is None or kind is None:
        raise InvalidTransactionError(errors)
    return ValidatedEdit(parsed_date, amount_minor, kind, merchant)
