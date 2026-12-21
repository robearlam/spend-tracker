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
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.db.repositories.insights import FeeRow
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.insights import (
    FeeCharge,
    Recommendation,
    enough_history,
    fees_recommendation,
    rank,
    total_saving,
)
from spend_tracker.domain.months import clamp_month, month_bounds, month_of, shift_month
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
class InsightsReport:
    has_any_transactions: bool
    month: str | None
    picker: MonthPicker | None
    items: list[InsightItem]  # ranked, biggest saving first
    total_saving_minor: int
    months_of_data: int
    enough_history: bool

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
    if ready:
        # Rules that compare with earlier months (T021 to T023) are added here.
        pass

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
    )
