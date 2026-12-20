"""The transactions list: one calendar month at a time, filtered and paged. Read-only."""

import datetime as dt
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.months import day_groups, month_bounds, month_of, parse_month, shift_month
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.domain.transaction_type import TransactionType

ALL_MONTHS = "all"


@dataclass(frozen=True, slots=True)
class TransactionRow:
    id: int
    date: dt.date
    description: str  # as printed on the statement
    merchant: str
    amount_minor: int
    type: str
    category_name: str
    colour_index: int
    note: str | None
    edited: bool


@dataclass(frozen=True, slots=True)
class CategoryOption:
    id: int
    name: str


@dataclass(frozen=True, slots=True)
class MonthPicker:
    """Where the month picker points. ``month`` is None for "All months"; ``previous`` and
    ``next`` are None when that arrow is disabled."""

    month: str | None
    previous: str | None
    next: str | None


@dataclass(frozen=True, slots=True)
class Pagination:
    page: int
    page_count: int
    first: int  # position of the first row shown (0 when there are none)
    last: int
    total: int
    pages: tuple[int | None, ...]  # the numbered window; None is an ellipsis


@dataclass(frozen=True, slots=True)
class TransactionList:
    rows: list[TransactionRow]
    month: str | None  # the month shown; None for all months, or when there is no data at all
    all_months: bool
    picker: MonthPicker | None  # None when there are no transactions at all
    search: str
    category_id: int | None
    kind: str | None
    categories: list[CategoryOption]
    pagination: Pagination
    spend_minor: int
    has_any_transactions: bool

    @property
    def filtered(self) -> bool:
        """Whether a search, category or type narrows the list."""
        return bool(self.search) or self.category_id is not None or self.kind is not None

    @property
    def days(self) -> list[tuple[dt.date, list[TransactionRow]]]:
        """The page's rows grouped by day, for the phone's day headings."""
        return day_groups(self.rows, key=lambda row: row.date)


def _resolve_month(requested: str | None, first: dt.date, last: dt.date) -> str | None:
    """The month to show: ``None`` for all months, else the asked one or the latest with data."""
    if requested == ALL_MONTHS:
        return None
    latest = month_of(last)
    month = parse_month(requested)
    if month is None or not month_of(first) <= month <= latest:
        return latest
    return month


def _window(page: int, page_count: int) -> tuple[int | None, ...]:
    shown = {1, page_count, page - 1, page, page + 1}
    if page < 3:
        shown |= {1, 2, 3}
    numbers = sorted(number for number in shown if 1 <= number <= page_count)
    window: list[int | None] = []
    previous = 0
    for number in numbers:
        if previous:
            if number - previous == 2:
                window.append(number - 1)  # a single missing page is shown, not elided
            elif number - previous > 2:
                window.append(None)
        window.append(number)
        previous = number
    return tuple(window)


def _empty_pagination() -> Pagination:
    return Pagination(page=1, page_count=1, first=0, last=0, total=0, pages=(1,))


def list_transactions(
    session: Session,
    *,
    month: str | None,
    search: str,
    category_id: int | None,
    kind: str | None,
    page: int,
) -> TransactionList:
    """The transactions to show for the asked month, filters and page.

    Unusable input falls back instead of failing: an unknown month shows the latest month with
    data, an unknown category or type is ignored, and a page out of range is clamped.
    """
    categories = [
        CategoryOption(row.id, row.name)
        for row in session.execute(
            select(Category.id, Category.name).order_by(Category.sort_order, Category.id)
        )
    ]
    resolved_category = category_id if category_id in {option.id for option in categories} else None
    resolved_kind = kind if kind in {str(t) for t in TransactionType} else None
    term = search.strip()

    span = queries.month_range(session)
    if span is None:
        return TransactionList(
            rows=[],
            month=None,
            all_months=False,
            picker=None,
            search=term,
            category_id=resolved_category,
            kind=resolved_kind,
            categories=categories,
            pagination=_empty_pagination(),
            spend_minor=0,
            has_any_transactions=False,
        )

    first, last = span
    chosen = _resolve_month(month, first, last)
    filters = TransactionFilters(
        date_range=month_bounds(chosen) if chosen is not None else None,
        search=term,
        category_id=resolved_category,
        kind=resolved_kind,
    )
    total, spend_minor = queries.count_and_spend(session, filters)
    page_count = max(1, math.ceil(total / TRANSACTIONS_PAGE_SIZE))
    current = min(max(page, 1), page_count)
    offset = (current - 1) * TRANSACTIONS_PAGE_SIZE
    records = queries.list_page(session, filters, TRANSACTIONS_PAGE_SIZE, offset)

    picker = (
        MonthPicker(month=None, previous=None, next=None)
        if chosen is None
        else MonthPicker(
            month=chosen,
            previous=shift_month(chosen, -1) if chosen > month_of(first) else None,
            next=shift_month(chosen, 1) if chosen < month_of(last) else None,
        )
    )
    return TransactionList(
        rows=[
            TransactionRow(
                id=record.id,
                date=record.date,
                description=record.description,
                merchant=record.merchant,
                amount_minor=record.amount_minor,
                type=record.type,
                category_name=record.category_name,
                colour_index=record.colour_index,
                note=record.note,
                edited=record.edited,
            )
            for record in records
        ],
        month=chosen,
        all_months=chosen is None,
        picker=picker,
        search=term,
        category_id=resolved_category,
        kind=resolved_kind,
        categories=categories,
        pagination=Pagination(
            page=current,
            page_count=page_count,
            first=offset + 1 if records else 0,
            last=offset + len(records),
            total=total,
            pages=_window(current, page_count),
        ),
        spend_minor=spend_minor,
        has_any_transactions=True,
    )
