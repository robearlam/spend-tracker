"""Recurring charges: which merchants are billed about monthly, and how an amount has moved.

Pure helpers shared by the price-change review check and the subscriptions audit. Money is integer
hundredths throughout; no float is used.
"""

import datetime as dt
from collections.abc import Iterable, Sequence
from itertools import pairwise

from spend_tracker.domain.thresholds import (
    PRICE_CHANGE_PERCENT,
    RECURRING_GAP_DAYS_MAX,
    RECURRING_GAP_DAYS_MIN,
    RECURRING_MIN_CHARGES,
)


def similar_amount(a_minor: int, b_minor: int, tolerance_percent: int) -> bool:
    """Whether ``a`` is within ``tolerance_percent`` of ``b`` (inclusive), relative to ``b``."""
    if b_minor <= 0:
        return a_minor == b_minor
    return abs(a_minor - b_minor) * 100 <= tolerance_percent * b_minor


def percent_change(new_minor: int, earlier_minor: int) -> int:
    """The signed whole-percent change from ``earlier`` to ``new``, half away from zero."""
    if earlier_minor <= 0:
        raise ValueError("percent change needs a positive earlier amount")
    numerator = (new_minor - earlier_minor) * 100
    magnitude = (2 * abs(numerator) + earlier_minor) // (2 * earlier_minor)
    return magnitude if numerator >= 0 else -magnitude


def group_by_month(charges: Iterable[tuple[dt.date, int]]) -> dict[tuple[int, int], list[int]]:
    """Amounts keyed by ``(year, month)``, in input order."""
    grouped: dict[tuple[int, int], list[int]] = {}
    for day, amount in charges:
        grouped.setdefault((day.year, day.month), []).append(amount)
    return grouped


def latest_recurring_amount(earlier: Sequence[tuple[dt.date, int]]) -> int | None:
    """The latest amount of a merchant that has been charged about monthly, else None.

    ``earlier`` is one merchant's earlier purchases, oldest first. It is recurring when the last
    three charges are each 25 to 35 days (inclusive) after the one before.
    """
    if len(earlier) < RECURRING_MIN_CHARGES:
        return None
    last = earlier[-RECURRING_MIN_CHARGES:]
    for (before, _), (after, _) in pairwise(last):
        if not RECURRING_GAP_DAYS_MIN <= (after - before).days <= RECURRING_GAP_DAYS_MAX:
            return None
    return last[-1][1]


def is_price_change(new_minor: int, earlier_minor: int) -> bool:
    """Whether ``new`` differs from ``earlier`` by more than the price-change percentage."""
    return not similar_amount(new_minor, earlier_minor, PRICE_CHANGE_PERCENT)
