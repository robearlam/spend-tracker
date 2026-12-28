"""Insights: ranked saving recommendations. Pure functions and dataclasses (PRD Feature 7).

A rule builds ``Recommendation`` values; ``rank`` orders them and ``total_saving`` adds up what
they would save in a year. Titles and details are templates with ``{name}`` placeholders and a
parallel ``amounts`` mapping, so this module never formats money: the page does, in the account's
currency (``{name}`` in full, ``{name:compact}`` without cents when the amount is whole).
"""

import datetime as dt
import enum
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from spend_tracker.domain.recurring import PriceRise, Subscription
from spend_tracker.domain.reports import divide_rounded
from spend_tracker.domain.thresholds import (
    CREEP_MERCHANTS_SHOWN,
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
    """The seven rules. ``budgets`` is never ranked: over-budget categories are shown on the
    Budgets card and the dashboard, which have no saving to rank."""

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
class MerchantIncrease:
    """A merchant behind a category increase: its spend in the category this month and how far
    that is above its own monthly average. ``is_new``: no positive spend there in the window."""

    merchant: str
    month_minor: int
    increase_minor: int
    is_new: bool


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


def merchant_increases(series: Sequence[MonthSeries]) -> list[MerchantIncrease]:
    """The ``CREEP_MERCHANTS_SHOWN`` merchants furthest above their own monthly average, largest
    increase first, then by name. Each series is one merchant's spend in one category."""
    found = []
    for each in series:
        above = _above(each)
        if above.excess_minor > 0:
            found.append(
                MerchantIncrease(
                    merchant=each.key,
                    month_minor=each.month_minor,
                    increase_minor=above.excess_minor,
                    is_new=not any(value > 0 for value in each.history_minor),
                )
            )
    found.sort(key=lambda increase: (-increase.increase_minor, increase.merchant))
    return found[:CREEP_MERCHANTS_SHOWN]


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


def _plural(count: int, singular: str, plural: str) -> str:
    return singular if count == 1 else plural


def subscription_groups(
    subscriptions: Sequence[Subscription],
    category_names: Mapping[int, str],
    other_ids: Collection[int],
) -> tuple[dict[int, list[Subscription]], list[Subscription]]:
    """The call-out groups (category id to its two or more subscriptions, never "Other") and the
    new subscriptions that are not inside a call-out. Both are in merchant order."""
    ordered = sorted(subscriptions, key=lambda sub: sub.merchant)
    by_category: dict[int, list[Subscription]] = {}
    for sub in ordered:
        if sub.category_id in category_names and sub.category_id not in other_ids:
            by_category.setdefault(sub.category_id, []).append(sub)
    call_outs = {key: each for key, each in by_category.items() if len(each) >= 2}
    new_notes = [sub for sub in ordered if sub.is_new and sub.category_id not in call_outs]
    return call_outs, new_notes


def covered_merchants(
    subscriptions: Sequence[Subscription],
    category_names: Mapping[int, str],
    other_ids: Collection[int],
) -> set[str]:
    """Merchants whose full annual cost a call-out or a "new this quarter" note already counts."""
    call_outs, new_notes = subscription_groups(subscriptions, category_names, other_ids)
    covered = {sub.merchant for each in call_outs.values() for sub in each}
    covered |= {sub.merchant for sub in new_notes}
    return covered


def subscriptions_recommendations(
    subscriptions: Sequence[Subscription],
    category_names: Mapping[int, str],
    other_ids: Collection[int],
) -> list[Recommendation]:
    """The subscriptions audit (no saving), a call-out for each category with two or more
    recurring payments (never "Other"), and a note for each new subscription that is not already
    inside a call-out. Savings are annual costs, so nothing is counted twice."""
    if not subscriptions:
        return []
    ordered = sorted(subscriptions, key=lambda sub: sub.merchant)
    count = len(ordered)
    monthly = sum(sub.monthly_minor for sub in ordered)
    annual = sum(sub.annual_minor for sub in ordered)
    names = ", ".join(_literal(sub.merchant) for sub in ordered)
    found = [
        Recommendation(
            kind=InsightKind.SUBSCRIPTIONS,
            key="audit",
            title=(
                f"{count} recurring {_plural(count, 'payment costs', 'payments cost')} "
                "{monthly}/month"
            ),
            detail=f"{{annual}}/year in total \u00b7 {names}",
            amounts=(("monthly", monthly), ("annual", annual)),
            saving_minor=None,
            transaction_ids=tuple(sub.latest.id for sub in ordered),
        )
    ]

    call_outs, new_notes = subscription_groups(ordered, category_names, other_ids)
    for category_id in sorted(call_outs):
        each = call_outs[category_id]
        category_monthly = sum(sub.monthly_minor for sub in each)
        category_annual = sum(sub.annual_minor for sub in each)
        found.append(
            Recommendation(
                kind=InsightKind.SUBSCRIPTIONS,
                key=f"category:{category_id}",
                title=(
                    f"You have {len(each)} recurring payments in "
                    f"{_literal(category_names[category_id])} costing {{annual}}/year"
                ),
                detail=(
                    "{monthly}/month in total \u00b7 "
                    + ", ".join(_literal(s.merchant) for s in each)
                ),
                amounts=(("monthly", category_monthly), ("annual", category_annual)),
                saving_minor=category_annual,
                transaction_ids=tuple(sub.latest.id for sub in each),
            )
        )

    for sub in new_notes:
        found.append(
            Recommendation(
                kind=InsightKind.SUBSCRIPTIONS,
                key=f"new:{sub.merchant}",
                title=f"{_literal(sub.merchant)} is new this quarter: {{monthly}}/month",
                detail="Cancelling it would save {annual}/year",
                amounts=(("monthly", sub.monthly_minor), ("annual", sub.annual_minor)),
                saving_minor=sub.annual_minor,
                transaction_ids=(sub.latest.id,),
            )
        )
    return found


def price_rise_recommendation(rise: PriceRise) -> Recommendation:
    saving = rise.increase_minor * 12
    return Recommendation(
        kind=InsightKind.PRICE_RISE,
        key=rise.merchant,
        title=f"{_literal(rise.merchant)} went up {{increase}}/month",
        detail="{before} to {now} a month",
        amounts=(
            ("increase", rise.increase_minor),
            ("before", rise.before_minor),
            ("now", rise.now_minor),
            ("saving", saving),
        ),
        saving_minor=saving,
        transaction_ids=tuple(charge.id for charge in rise.charges),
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


def history_note() -> str:
    """What the page says when there is not enough history yet (the one copy of this text)."""
    return f"Import at least {INSIGHTS_MIN_MONTHS} months of statements for recommendations"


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
