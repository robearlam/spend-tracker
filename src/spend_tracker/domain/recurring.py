"""Recurring charges: which merchants are billed about monthly, and how an amount has moved.

Pure helpers shared by the price-change review check and the subscriptions audit. Money is integer
hundredths throughout; no float is used.
"""

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from spend_tracker.domain.months import month_bounds, month_of, shift_month
from spend_tracker.domain.thresholds import (
    PRICE_CHANGE_PERCENT,
    PRICE_RISE_WINDOW_MONTHS,
    RECURRING_GAP_DAYS_MAX,
    RECURRING_GAP_DAYS_MIN,
    RECURRING_MIN_CHARGES,
    SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT,
    SUBSCRIPTION_MIN_MONTHS,
    SUBSCRIPTION_NEW_MONTHS,
    SUBSCRIPTION_WINDOW_MONTHS,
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


@dataclass(frozen=True, slots=True)
class Charge:
    """One purchase of a merchant (refunds and repayments are never passed in)."""

    id: int
    date: dt.date
    description: str
    amount_minor: int
    category_id: int


@dataclass(frozen=True, slots=True)
class Subscription:
    """A recurring payment, at its cost in the selected month."""

    merchant: str
    category_id: int
    monthly_minor: int
    annual_minor: int
    last_date: dt.date
    latest: Charge
    is_new: bool


@dataclass(frozen=True, slots=True)
class PriceRise:
    """A recurring payment whose charge went up. ``month`` is the month of the higher charge;
    ``charges`` are the charge before and the one after."""

    merchant: str
    month: str
    before_minor: int
    now_minor: int
    increase_minor: int
    percent: int
    charges: tuple[Charge, Charge]


def within_band(low_minor: int, high_minor: int, percent: int) -> bool:
    """Whether ``high`` is at most ``percent`` percent above ``low``, that allowance rounded half
    up to the cent. Pure integer arithmetic: 16.99 allows up to 18.69, not 18.70."""
    allowance = (2 * low_minor * percent + 100) // 200
    return low_minor <= high_minor and high_minor - low_minor <= allowance


def _close(a_minor: int, b_minor: int) -> bool:
    """Whether two amounts are within the subscription tolerance band of each other."""
    return within_band(
        min(a_minor, b_minor), max(a_minor, b_minor), SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT
    )


def monthly_charges(charges: Iterable[Charge]) -> dict[str, Charge]:
    """Each month (``YYYY-MM``) mapped to the charge that stands for it (ties: the lowest id).

    Usually that is the largest. When the month's largest charge is more than the tolerance band
    above its smallest, the larger ones are one-offs and the smallest stands for the month."""
    grouped: dict[str, list[Charge]] = {}
    for charge in charges:
        grouped.setdefault(month_of(charge.date), []).append(charge)
    chosen: dict[str, Charge] = {}
    for month, each in grouped.items():
        smallest = min(each, key=lambda charge: (charge.amount_minor, charge.id))
        largest = min(each, key=lambda charge: (-charge.amount_minor, charge.id))
        chosen[month] = largest if _close(smallest.amount_minor, largest.amount_minor) else smallest
    return chosen


def recurring_run(by_month: Mapping[str, Charge], months: Sequence[str]) -> list[Charge] | None:
    """The charges that make a merchant recurring in ``months`` (oldest first), or None.

    Each charge in the window is tried as the lowest of a group of charges within the band above
    it. The largest group wins (ties: the one ending latest, then the lowest anchor) and counts
    when it has at least ``SUBSCRIPTION_MIN_MONTHS`` charges.
    """
    window = [(month, by_month[month]) for month in months if month in by_month]
    best: list[tuple[str, Charge]] = []
    best_key: tuple[int, str, int] | None = None
    for _, anchor in window:
        group = [
            (month, charge)
            for month, charge in window
            if within_band(
                anchor.amount_minor, charge.amount_minor, SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT
            )
        ]
        key = (len(group), group[-1][0], -anchor.amount_minor)
        if best_key is None or key > best_key:
            best, best_key = group, key
    if len(best) < SUBSCRIPTION_MIN_MONTHS:
        return None
    return [charge for _, charge in best]


def _window_ending(month: str) -> list[str]:
    return [shift_month(month, -back) for back in range(SUBSCRIPTION_WINDOW_MONTHS - 1, -1, -1)]


def _previous_charged_month(by_month: Mapping[str, Charge], month: str) -> str | None:
    """The latest charged month before ``month``, at most ``SUBSCRIPTION_WINDOW_MONTHS`` back."""
    for gap in range(1, SUBSCRIPTION_WINDOW_MONTHS + 1):
        earlier = shift_month(month, -gap)
        if earlier in by_month:
            return earlier
    return None


def find_subscription(
    merchant: str,
    charges: Iterable[Charge],
    selected: str,
    first_ever: dt.date,
) -> Subscription | None:
    """The merchant as a recurring payment in ``selected``, or None.

    It needs a charge in the selected month and a run of charges (``recurring_run``) in the
    ``SUBSCRIPTION_WINDOW_MONTHS`` months ending there. Its cost is the selected month's charge.
    It is new when its first-ever purchase falls in the selected month or the
    ``SUBSCRIPTION_NEW_MONTHS - 1`` months before it.
    """
    by_month = monthly_charges(charges)
    latest = by_month.get(selected)
    if latest is None or recurring_run(by_month, _window_ending(selected)) is None:
        return None
    new_from, _ = month_bounds(shift_month(selected, -(SUBSCRIPTION_NEW_MONTHS - 1)))
    return Subscription(
        merchant=merchant,
        category_id=latest.category_id,
        monthly_minor=latest.amount_minor,
        annual_minor=latest.amount_minor * 12,
        last_date=latest.date,
        latest=latest,
        is_new=first_ever >= new_from,
    )


def find_price_rise(merchant: str, charges: Iterable[Charge], selected: str) -> PriceRise | None:
    """The newest price rise of a recurring merchant inside the ``PRICE_RISE_WINDOW_MONTHS``
    months ending at ``selected``, or None.

    A rise is a month whose charge is above the previous charge, when the merchant was recurring
    up to that previous charge (and it was no more than ``SUBSCRIPTION_WINDOW_MONTHS`` months
    earlier). It is reported only while the selected month's charge is still at the risen level
    (within the tolerance band of the higher charge); a higher charge the merchant has fallen back
    from is skipped and older months are tried.
    """
    by_month = monthly_charges(charges)
    current = by_month.get(selected)
    if current is None:
        return None
    for back in range(PRICE_RISE_WINDOW_MONTHS):
        month = shift_month(selected, -back)
        after = by_month.get(month)
        if after is None:
            continue
        earlier = _previous_charged_month(by_month, month)
        if earlier is None:
            continue
        before = by_month[earlier]
        if after.amount_minor <= before.amount_minor:
            continue
        run = recurring_run(by_month, _window_ending(earlier))
        if run is None or before not in run:
            continue
        if not _close(current.amount_minor, after.amount_minor):
            continue  # that higher charge was a one-off: the selected month is back down
        increase = after.amount_minor - before.amount_minor
        return PriceRise(
            merchant=merchant,
            month=month,
            before_minor=before.amount_minor,
            now_minor=after.amount_minor,
            increase_minor=increase,
            percent=percent_change(after.amount_minor, before.amount_minor),
            charges=(before, after),
        )
    return None
