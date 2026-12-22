"""Why a payment is flagged for review, and how each reason is worded (PRD Feature 5).

A flag stores a reason code and a few numbers (``params``); the words are made here, at read time,
so they follow the account's currency.
"""

import calendar
import datetime as dt
from collections.abc import Mapping, Sequence
from enum import StrEnum
from fractions import Fraction

from spend_tracker.domain.currencies import Currency
from spend_tracker.domain.money import format_money
from spend_tracker.domain.thresholds import (
    ANOMALY_AMOUNT_MULTIPLE,
    ANOMALY_HISTORY_MONTHS,
    ANOMALY_MEDIAN_MONTHS,
    NEW_MERCHANT_MIN_MINOR,
)


class FlagReason(StrEnum):
    UNCATEGORISED = "uncategorised"
    UNUSUAL_AMOUNT = "unusual_amount"
    NEW_MERCHANT = "new_merchant"
    PRICE_CHANGE = "price_change"


# The order reasons are listed in (the import-done bullets).
REASON_ORDER: tuple[FlagReason, ...] = tuple(FlagReason)


# A "couldn't categorise" flag that a group save keeps, so that Undo can list the transaction again
# (ADR-009). The sweep of resolved flags leaves it. It reads as "uncategorised" and is not a
# FlagReason, so the import-done summary never lists it.
UNCATEGORISED_KEPT = "uncategorised_kept"

Params = Mapping[str, int | str]


def median(amounts: Sequence[int]) -> Fraction:
    """The middle amount; the mean of the two middle ones for an even count. Exact."""
    if not amounts:
        raise ValueError("median of no amounts")
    ordered = sorted(amounts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Fraction(ordered[middle])
    return Fraction(ordered[middle - 1] + ordered[middle], 2)


def add_months(day: dt.date, months: int) -> dt.date:
    """``day`` moved by whole calendar months, clamped to the end of a shorter month."""
    index = day.year * 12 + (day.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    return dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def has_history(earliest: dt.date | None, on_date: dt.date) -> bool:
    """Whether the database held at least three calendar months before ``on_date``."""
    if earliest is None:
        return False
    return on_date >= add_months(earliest, ANOMALY_HISTORY_MONTHS)


def median_window_start(on_date: dt.date) -> dt.date:
    """The first day whose purchases count towards the median for a payment on ``on_date``."""
    return add_months(on_date, -ANOMALY_MEDIAN_MONTHS)


def is_unusual_amount(amount_minor: int, median_minor: Fraction) -> bool:
    """Strictly more than three times the category median."""
    return amount_minor > ANOMALY_AMOUNT_MULTIPLE * median_minor


def is_new_merchant_over(amount_minor: int, is_first: bool) -> bool:
    """A first payment to a merchant, strictly over the limit."""
    return is_first and amount_minor > NEW_MERCHANT_MIN_MINOR


def _whole(amount_minor: int, currency: Currency) -> str:
    """An amount without ``.00`` when it is whole: ``$150`` but ``$150.50``."""
    text = format_money(amount_minor, currency)
    return text.removesuffix(".00") if currency.decimals == 2 else text


def reason_text(code: FlagReason, params: Params, currency: Currency) -> str:
    """The chip text of one reason."""
    if code == FlagReason.UNCATEGORISED:
        return "Couldn't categorise"
    if code == FlagReason.UNUSUAL_AMOUNT:
        return f"{params['multiple']}\u00d7 your usual {params['category']} spend"
    if code == FlagReason.NEW_MERCHANT:
        threshold = int(params["threshold_minor"])
        return f"First payment to this merchant, over {_whole(threshold, currency)}"
    change = int(params["change_percent"])
    direction = "increased" if change >= 0 else "decreased"
    return f"Recurring payment {direction} {abs(change)}%"


def reason_summary(code: FlagReason, count: int) -> str:
    """One bullet of the import-done card: ``2 couldn't be categorised``."""
    one = count == 1
    if code == FlagReason.UNCATEGORISED:
        return f"{count} couldn't be categorised"
    if code == FlagReason.UNUSUAL_AMOUNT:
        verb = "is" if one else "are"
        return f"{count} {verb} much higher than usual for {'its' if one else 'their'} category"
    if code == FlagReason.NEW_MERCHANT:
        noun = "first payment" if one else "first payments"
        return f"{count} {noun} to a merchant, over the usual limit"
    noun = "recurring payment" if one else "recurring payments"
    return f"{count} {noun} changed in price"
