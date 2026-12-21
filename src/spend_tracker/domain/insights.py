"""Insights: ranked saving recommendations. Pure functions and dataclasses (PRD Feature 7).

A rule builds ``Recommendation`` values; ``rank`` orders them and ``total_saving`` adds up what
they would save in a year. Titles and details are templates with ``{name}`` placeholders and a
parallel ``amounts`` mapping, so this module never formats money: the page does, in the account's
currency (``{name}`` in full, ``{name:compact}`` without cents when the amount is whole).
"""

import datetime as dt
import enum
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass

from spend_tracker.domain.reports import divide_rounded
from spend_tracker.domain.thresholds import (
    CREEP_MIN_MINOR,
    CREEP_PERCENT,
    FEE_KEYWORDS,
    INSIGHTS_MIN_MONTHS,
    RISER_COUNT,
    RISER_MIN_INCREASE_MINOR,
    SMALL_PURCHASE_MAX_MINOR,
    SMALL_PURCHASE_MIN_COUNT,
)

FEES_KEY = "fees"

_INTEREST_TIP = "Paying your balance in full each month avoids interest."
_FOREIGN_TIP = "A card with no foreign transaction fee avoids these charges."
_GENERAL_TIP = "Paying on time and staying under your limit avoids these charges."


class InsightKind(enum.StrEnum):
    """The seven rules. ``fees``, ``creep``, ``small_purchases`` and ``risers`` are produced so
    far; the rest arrive with later tasks."""

    CREEP = "creep"
    SUBSCRIPTIONS = "subscriptions"
    PRICE_RISE = "price_rise"
    SMALL_PURCHASES = "small_purchases"
    FEES = "fees"
    RISERS = "risers"
    BUDGETS = "budgets"


class FeeKind(enum.StrEnum):
    INTEREST = "interest"
    FOREIGN = "foreign"
    OTHER = "other"


_TIPS = (
    (FeeKind.INTEREST, _INTEREST_TIP),
    (FeeKind.FOREIGN, _FOREIGN_TIP),
    (FeeKind.OTHER, _GENERAL_TIP),
)

_FEE_KIND_OF_KEYWORD = {
    "INTEREST": FeeKind.INTEREST,
    "LATE FEE": FeeKind.OTHER,
    "OVERLIMIT": FeeKind.OTHER,
    "FOREIGN TRANSACTION FEE": FeeKind.FOREIGN,
    "INTL TRANSACTION FEE": FeeKind.FOREIGN,
    "CASH ADVANCE": FeeKind.OTHER,
}


@dataclass(frozen=True, slots=True)
class Recommendation:
    """One recommendation. ``saving_minor`` is a year's saving in hundredths, or None when the
    entry has no saving to add up. ``amounts`` fills the ``{name}`` placeholders of the texts."""

    kind: InsightKind
    key: str
    title: str
    detail: str
    amounts: tuple[tuple[str, int], ...]
    saving_minor: int | None
    transaction_ids: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class FeeCharge:
    """A purchase that may be a fee or an interest charge."""

    id: int
    date: dt.date
    description: str
    amount_minor: int
    in_fee_category: bool


@dataclass(frozen=True, slots=True)
class MonthSeries:
    """One category's or merchant's spend: the selected month, and each window month (oldest
    first). ``key`` is the category id as text, or the merchant name."""

    key: str
    name: str
    month_minor: int
    history_minor: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class AboveAverage:
    """A category or merchant whose month is above its monthly average."""

    key: str
    name: str
    month_minor: int
    average_minor: int
    excess_minor: int
    percent: int  # whole percent above the average; 0 when there is no positive average


@dataclass(frozen=True, slots=True)
class MonthPurchase:
    """A purchase in the selected month (refunds and repayments are left out)."""

    id: int
    merchant: str
    amount_minor: int


@dataclass(frozen=True, slots=True)
class SmallPurchases:
    merchant: str
    count: int
    total_minor: int
    transaction_ids: tuple[int, ...]


def _literal(text: str) -> str:
    """``text`` escaped so a title template shows it unchanged (braces doubled)."""
    return text.replace("{", "{{").replace("}", "}}")


def monthly_average(history: Sequence[int]) -> int:
    """The average of the monthly totals in hundredths; a negative month counts as 0, and an
    empty history averages 0."""
    if not history:
        return 0
    return divide_rounded(sum(max(value, 0) for value in history), len(history))


def _above(series: MonthSeries) -> AboveAverage:
    average = monthly_average(series.history_minor)
    excess = series.month_minor - average
    percent = divide_rounded(excess * 100, average) if average > 0 else 0
    return AboveAverage(series.key, series.name, series.month_minor, average, excess, percent)


def category_creep(series: Sequence[MonthSeries]) -> list[AboveAverage]:
    """Categories well above their average: more than ``CREEP_PERCENT`` and at least
    ``CREEP_MIN_MINOR`` over it. Biggest excess first, then by name."""
    found = []
    for each in series:
        above = _above(each)
        if (
            above.month_minor > 0
            and above.average_minor > 0
            and above.excess_minor * 100 > above.average_minor * CREEP_PERCENT
            and above.excess_minor >= CREEP_MIN_MINOR
        ):
            found.append(above)
    return sorted(found, key=lambda above: (-above.excess_minor, above.name))


def creep_recommendation(found: AboveAverage, transaction_ids: Sequence[int]) -> Recommendation:
    return Recommendation(
        kind=InsightKind.CREEP,
        key=found.key,
        title=(
            f"{_literal(found.name)} is {{excess:compact}} ({found.percent}%) "
            "above your 12-month average"
        ),
        detail="{month_total} this month \u00b7 average {average}",
        amounts=(
            ("excess", found.excess_minor),
            ("month_total", found.month_minor),
            ("average", found.average_minor),
            ("saving", found.excess_minor * 12),
        ),
        saving_minor=found.excess_minor * 12,
        transaction_ids=tuple(transaction_ids),
    )


def frequent_small_purchases(purchases: Sequence[MonthPurchase]) -> list[SmallPurchases]:
    """Merchants with at least ``SMALL_PURCHASE_MIN_COUNT`` purchases under
    ``SMALL_PURCHASE_MAX_MINOR`` in the month. Most purchases first, then by name."""
    by_merchant: dict[str, list[MonthPurchase]] = {}
    for purchase in purchases:
        if purchase.amount_minor < SMALL_PURCHASE_MAX_MINOR:
            by_merchant.setdefault(purchase.merchant, []).append(purchase)
    found = [
        SmallPurchases(
            merchant=merchant,
            count=len(each),
            total_minor=sum(p.amount_minor for p in each),
            transaction_ids=tuple(p.id for p in each),
        )
        for merchant, each in by_merchant.items()
        if len(each) >= SMALL_PURCHASE_MIN_COUNT
    ]
    return sorted(found, key=lambda small: (-small.count, small.merchant))


def small_purchases_recommendation(found: SmallPurchases) -> Recommendation:
    saving = found.total_minor * 6  # half the month's total, over twelve months
    return Recommendation(
        kind=InsightKind.SMALL_PURCHASES,
        key=found.merchant,
        title=(
            f"{found.count} purchases at {_literal(found.merchant)} this month "
            "({month_total:compact})"
        ),
        detail="Halving that would save about {saving:compact}/year",
        amounts=(("month_total", found.total_minor), ("saving", saving)),
        saving_minor=saving,
        transaction_ids=found.transaction_ids,
    )


def biggest_risers(series: Sequence[MonthSeries], skip: Collection[str]) -> list[AboveAverage]:
    """The ``RISER_COUNT`` merchants whose month is furthest above their average (by at least
    ``RISER_MIN_INCREASE_MINOR``), skipping ``skip`` and merchants with no earlier spend."""
    found = []
    for each in series:
        if each.key in skip or not any(value > 0 for value in each.history_minor):
            continue
        above = _above(each)
        if above.excess_minor >= RISER_MIN_INCREASE_MINOR:
            found.append(above)
    found.sort(key=lambda above: (-above.excess_minor, above.name))
    return found[:RISER_COUNT]


def riser_recommendation(found: AboveAverage, transaction_ids: Sequence[int]) -> Recommendation:
    return Recommendation(
        kind=InsightKind.RISERS,
        key=found.key,
        title=(
            f"You spent {{increase:compact}} more at {_literal(found.name)} "
            "than your 12-month average"
        ),
        detail="{month_total} this month \u00b7 average {average}",
        amounts=(
            ("increase", found.excess_minor),
            ("month_total", found.month_minor),
            ("average", found.average_minor),
            ("saving", found.excess_minor * 12),
        ),
        saving_minor=found.excess_minor * 12,
        transaction_ids=tuple(transaction_ids),
    )


def rank(items: Iterable[Recommendation]) -> list[Recommendation]:
    """Biggest saving first; entries without a saving last; ties by kind, then key."""
    return sorted(
        items,
        key=lambda item: (
            item.saving_minor is None,
            -(item.saving_minor or 0),
            str(item.kind),
            item.key,
        ),
    )


def total_saving(items: Iterable[Recommendation]) -> int:
    """What the recommendations would save in a year, in hundredths (no saving counts as 0)."""
    return sum(item.saving_minor or 0 for item in items)


def enough_history(months_with_data: int) -> bool:
    """Whether the rules that compare with earlier months may run."""
    return months_with_data >= INSIGHTS_MIN_MONTHS


def fee_kinds(description: str) -> set[FeeKind]:
    """The kinds of fee the description's keywords name (case-insensitive); empty when none."""
    upper = description.upper()
    return {_FEE_KIND_OF_KEYWORD[word] for word in FEE_KEYWORDS if word in upper}


def _tips(charges: Sequence[FeeCharge]) -> list[str]:
    kinds: set[FeeKind] = set()
    for charge in charges:
        kinds |= fee_kinds(charge.description) or {FeeKind.OTHER}
    return [tip for kind, tip in _TIPS if kind in kinds]


def fees_recommendation(
    month_charges: Sequence[FeeCharge], window_total_minor: int
) -> Recommendation | None:
    """The fees and interest recommendation, or None.

    ``month_charges`` are the selected month's fee purchases; ``window_total_minor`` is the net
    total (purchases minus refunds) of the same kind of charges over the year to that month, which
    is the saving. With no charges, or a year total that is not positive, there is nothing to say.
    """
    if not month_charges or window_total_minor <= 0:
        return None
    month_total = sum(charge.amount_minor for charge in month_charges)
    return Recommendation(
        kind=InsightKind.FEES,
        key=FEES_KEY,
        title="You paid {month_total} in fees and interest this month",
        detail=" ".join(_tips(month_charges)),
        amounts=(("month_total", month_total), ("saving", window_total_minor)),
        saving_minor=window_total_minor,
        transaction_ids=tuple(charge.id for charge in month_charges),
    )
