"""The Insights page: ranked recommendations for one month.

Rules that need no history (fees and interest) always run; rules that compare with earlier months
run only when the selected month has at least ``INSIGHTS_MIN_MONTHS`` calendar months of data up to
and including it. Reads only, so nothing here commits. Logs hold counts, never descriptions.
"""

import datetime as dt
import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import insights as queries
from spend_tracker.db.repositories import reports as report_queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.db.repositories.insights import FeeRow, SpendRow
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.insights import (
    FeeCharge,
    MonthPurchase,
    MonthSeries,
    Recommendation,
    biggest_risers,
    category_creep,
    creep_recommendation,
    enough_history,
    fees_recommendation,
    frequent_small_purchases,
    rank,
    riser_recommendation,
    small_purchases_recommendation,
    total_saving,
)
from spend_tracker.domain.months import clamp_month, month_bounds, month_of, shift_month
from spend_tracker.domain.reports import average_window
from spend_tracker.domain.thresholds import FEE_KEYWORDS, FEES_WINDOW_MONTHS
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services.transactions import MonthPicker

logger = logging.getLogger(__name__)

_FEES_CATEGORY_KEY = next(
    category.name.lower() for category in DEFAULT_CATEGORIES if category.key == "fees_interest"
)


@dataclass(frozen=True, slots=True)
class LinkedTransaction:
    """A transaction behind a recommendation; ``month`` is its own month, for the link."""

    id: int
    date: dt.date
    description: str
    amount_minor: int
    month: str


@dataclass(frozen=True, slots=True)
class InsightItem:
    recommendation: Recommendation
    transactions: list[LinkedTransaction]


@dataclass(frozen=True, slots=True)
class AboveUsual:
    """A category above its 12-month average, shown in the "Above your usual" card."""

    category_id: int
    name: str
    colour_index: int
    title: str
    detail: str
    amounts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class InsightsReport:
    has_any_transactions: bool
    month: str | None
    picker: MonthPicker | None
    items: list[InsightItem]  # ranked, biggest saving first
    total_saving_minor: int
    months_of_data: int
    enough_history: bool
    above_usual: list[AboveUsual]  # the creep categories, for the "Above your usual" card

    @property
    def has_saving(self) -> bool:
        """Whether any listed recommendation has a saving, so a total is worth showing."""
        return any(item.recommendation.saving_minor is not None for item in self.items)


def _empty_report() -> InsightsReport:
    return InsightsReport(
        has_any_transactions=False,
        month=None,
        picker=None,
        items=[],
        total_saving_minor=0,
        months_of_data=0,
        enough_history=False,
        above_usual=[],
    )


def _fees_category_id(session: Session) -> int | None:
    """The Fees & Interest category's id, or None when it was deleted. A renamed one is not found
    by name, which is fine: the keywords still catch the charges."""
    return session.scalar(select(Category.id).where(Category.name_key == _FEES_CATEGORY_KEY))


def _fees_item(session: Session, selected: str) -> InsightItem | None:
    first, _ = month_bounds(shift_month(selected, 1 - FEES_WINDOW_MONTHS))
    month_first, after = month_bounds(selected)
    rows = queries.fee_candidates(session, first, after, FEE_KEYWORDS, _fees_category_id(session))
    window_total = sum(
        row.amount_minor if row.type == TransactionType.PURCHASE else -row.amount_minor
        for row in rows
    )
    in_month = [
        row
        for row in rows
        if row.type == TransactionType.PURCHASE and month_first <= row.date < after
    ]
    charges = [
        FeeCharge(row.id, row.date, row.description, row.amount_minor, row.in_fee_category)
        for row in in_month
    ]
    recommendation = fees_recommendation(charges, window_total)
    if recommendation is None:
        return None
    return InsightItem(recommendation, [_linked(row) for row in in_month])


def _linked(row: FeeRow) -> LinkedTransaction:
    return LinkedTransaction(
        row.id, row.date, row.description, row.amount_minor, month_of(row.date)
    )


def _linked_spend(row: SpendRow) -> LinkedTransaction:
    """A refund is linked with a negative amount, so it shows with a minus sign."""
    amount = row.amount_minor if row.type == TransactionType.PURCHASE else -row.amount_minor
    return LinkedTransaction(row.id, row.date, row.description, amount, month_of(row.date))


def _history_items(
    session: Session, selected: str, first_month: str
) -> tuple[list[InsightItem], list[AboveUsual]]:
    """Category creep, frequent small purchases and biggest risers for ``selected``."""
    window = average_window(selected, first_month)
    month_first, after = month_bounds(selected)
    first, _ = month_bounds(window[0] if window else selected)

    category_totals: dict[tuple[str, int], int] = {
        (month, category_id): spend
        for month, category_id, spend, _count in report_queries.spend_by_month_and_category(
            session, first, after
        )
    }
    merchant_totals: dict[tuple[str, str], int] = {
        (month, merchant): spend
        for month, merchant, spend in queries.merchant_spend_by_month(session, first, after)
    }
    month_rows = queries.month_spending(session, month_first, after)
    categories = {
        int(row[0]): (str(row[1]), int(row[2]))
        for row in session.execute(select(Category.id, Category.name, Category.colour_index))
    }
    # "Other" is the catch-all for unmatched payments, so it is not a spending habit to compare.
    other_ids = set(session.scalars(select(Category.id).where(Category.is_other.is_(True))))

    category_ids = {row.category_id for row in month_rows}
    category_series = [
        MonthSeries(
            key=str(category_id),
            name=categories[category_id][0],
            month_minor=category_totals.get((selected, category_id), 0),
            history_minor=tuple(category_totals.get((m, category_id), 0) for m in window),
        )
        for category_id in sorted(category_ids)
        if category_id in categories
        and category_id not in other_ids
        and category_totals.get((selected, category_id), 0) > 0
    ]
    merchants = sorted({row.merchant for row in month_rows})
    merchant_series = [
        MonthSeries(
            key=merchant,
            name=merchant,
            month_minor=merchant_totals.get((selected, merchant), 0),
            history_minor=tuple(merchant_totals.get((m, merchant), 0) for m in window),
        )
        for merchant in merchants
    ]

    items: list[InsightItem] = []
    above_usual: list[AboveUsual] = []

    creeping = category_creep(category_series)
    for found in creeping:
        rows = [row for row in month_rows if str(row.category_id) == found.key]
        recommendation = creep_recommendation(found, [row.id for row in rows])
        items.append(InsightItem(recommendation, [_linked_spend(row) for row in rows]))
        name, colour_index = categories[int(found.key)]
        above_usual.append(
            AboveUsual(
                category_id=int(found.key),
                name=name,
                colour_index=colour_index,
                title=recommendation.title,
                detail=recommendation.detail,
                amounts=recommendation.amounts,
            )
        )

    purchases = [
        MonthPurchase(row.id, row.merchant, row.amount_minor)
        for row in month_rows
        if row.type == TransactionType.PURCHASE
    ]
    small = frequent_small_purchases(purchases)
    by_id = {row.id: row for row in month_rows}
    for each in small:
        recommendation = small_purchases_recommendation(each)
        items.append(
            InsightItem(recommendation, [_linked_spend(by_id[i]) for i in each.transaction_ids])
        )

    creep_ids = {int(found.key) for found in creeping}
    skip = {row.merchant for row in month_rows if row.category_id in creep_ids}
    skip |= {each.merchant for each in small}
    for found in biggest_risers(merchant_series, skip):
        rows = [row for row in month_rows if row.merchant == found.key]
        recommendation = riser_recommendation(found, [row.id for row in rows])
        items.append(InsightItem(recommendation, [_linked_spend(row) for row in rows]))

    logger.debug(
        "History rules: %d creep, %d small purchases, %d items",
        len(creeping),
        len(small),
        len(items),
    )
    return items, above_usual


def insights_for_month(session: Session, month: str | None) -> InsightsReport:
    """The recommendations for ``month`` (the latest month with data by default).

    An unknown, malformed or out-of-range month falls back to the latest.
    """
    span = tx_queries.month_range(session)
    if span is None:
        return _empty_report()
    first_day, last_day = span
    first_month, last_month = month_of(first_day), month_of(last_day)
    selected = clamp_month(month, first_day, last_day)
    picker = MonthPicker(
        month=selected,
        previous=shift_month(selected, -1) if selected > first_month else None,
        next=shift_month(selected, 1) if selected < last_month else None,
    )

    _, after = month_bounds(selected)
    months_of_data = queries.months_with_data_until(session, after)
    ready = enough_history(months_of_data)

    items: list[InsightItem] = []
    fees = _fees_item(session, selected)
    if fees is not None:
        items.append(fees)
    above_usual: list[AboveUsual] = []
    if ready:
        history_items, above_usual = _history_items(session, selected, first_month)
        items.extend(history_items)
        # Rules that need subscriptions and budgets (T022, T023) are added here.

    by_key = {(item.recommendation.kind, item.recommendation.key): item for item in items}
    ranked = [by_key[(each.kind, each.key)] for each in rank(item.recommendation for item in items)]
    logger.debug("Insights built: %d recommendations", len(ranked))
    return InsightsReport(
        has_any_transactions=True,
        month=selected,
        picker=picker,
        items=ranked,
        total_saving_minor=total_saving(item.recommendation for item in ranked),
        months_of_data=months_of_data,
        enough_history=ready,
        above_usual=above_usual,
    )
