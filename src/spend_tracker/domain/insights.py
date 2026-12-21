"""Insights: ranked saving recommendations. Pure functions and dataclasses (PRD Feature 7).

A rule builds ``Recommendation`` values; ``rank`` orders them and ``total_saving`` adds up what
they would save in a year. Titles and details are templates with ``{name}`` placeholders and a
parallel ``amounts`` mapping, so this module never formats money: the page does, in the account's
currency (``{name}`` in full, ``{name:compact}`` without cents when the amount is whole).
"""

import datetime as dt
import enum
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from spend_tracker.domain.thresholds import FEE_KEYWORDS, INSIGHTS_MIN_MONTHS

FEES_KEY = "fees"

_INTEREST_TIP = "Paying your balance in full each month avoids interest."
_FOREIGN_TIP = "A card with no foreign transaction fee avoids these charges."
_GENERAL_TIP = "Paying on time and staying under your limit avoids these charges."


class InsightKind(enum.StrEnum):
    """The seven rules. Only ``fees`` is produced so far; the rest arrive with later tasks."""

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
