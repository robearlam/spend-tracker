"""The transactions list (one calendar month at a time, filtered and paged) and the edit drawer."""

import datetime as dt
import logging
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.categorisation import CategorisedBy
from spend_tracker.domain.errors import TransactionNotFoundError, UnknownCategoryError
from spend_tracker.domain.months import day_groups, month_bounds, month_of, parse_month, shift_month
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import rules
from spend_tracker.services.categories import CategoryChoice, category_choices
from spend_tracker.services.paging import Pagination, build_pagination, empty_pagination
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)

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
            pagination=empty_pagination(),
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
    pagination = build_pagination(page, page_count, total, TRANSACTIONS_PAGE_SIZE)
    offset = (pagination.page - 1) * TRANSACTIONS_PAGE_SIZE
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
        pagination=pagination,
        spend_minor=spend_minor,
        has_any_transactions=True,
    )


# -- the edit drawer ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EditView:
    """What the edit drawer shows for one transaction."""

    id: int
    description: str  # as printed on the statement
    merchant: str
    date: dt.date
    amount_minor: int
    type: str
    category_id: int
    category_name: str
    colour_index: int
    note: str
    categories: list[CategoryChoice]


@dataclass(frozen=True, slots=True)
class SaveResult:
    category_changed: bool
    rule_created: bool
    recategorised: int  # other transactions moved by the rule


def get_edit_view(session: Session, transaction_id: int) -> EditView:
    """The drawer's content. Raises ``TransactionNotFoundError`` for a missing id or a repayment."""
    found = queries.get_editable(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    choices = category_choices(session)
    current = next(choice for choice in choices if choice.id == found.category_id)
    return EditView(
        id=found.id,
        description=found.original_description,
        merchant=found.merchant,
        date=found.date,
        amount_minor=found.amount_minor,
        type=found.type,
        category_id=current.id,
        category_name=current.name,
        colour_index=current.colour_index,
        note=found.note or "",
        categories=choices,
    )


def newest_editable_id(session: Session) -> int | None:
    """The newest transaction that has an edit drawer, or None when there is none."""
    return queries.newest_editable_id(session)


def save_edit(
    session: Session,
    clock: Clock,
    transaction_id: int,
    *,
    category_id: int,
    note: str | None,
    remember_rule: bool,
    rule_keyword: str,
) -> SaveResult:
    """Save the drawer: the category and the note.

    ``note`` of None keeps the note, an empty one clears it. A changed category is the user's own
    choice (``categorised_by = user``); unless ``remember_rule`` is off it also becomes a learned
    rule (``rule_keyword`` is its text; blank means the merchant) and the other transactions the
    rule matches are moved. An unchanged category never makes a rule. One commit.

    Raises ``TransactionNotFoundError`` and ``UnknownCategoryError`` and then changes nothing.
    """
    found = queries.get_editable(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    if session.get(Category, category_id) is None:
        raise UnknownCategoryError

    if note is not None:
        found.note = note.strip() or None
    changed = found.category_id != category_id
    created = False
    moved = 0
    if changed:
        found.category_id = category_id
        found.categorised_by = str(CategorisedBy.USER)
        session.flush()
        if remember_rule:
            learned = rules.learn_rule(
                session,
                clock,
                merchant=found.merchant,
                keyword=rule_keyword,
                category_id=category_id,
            )
            created = learned.created
            moved = rules.recategorise_matching(
                session,
                kind=learned.kind,
                value=learned.value,
                category_id=category_id,
                exclude_id=found.id,
            )
            logger.info("Rule learned: id %d, %d transactions moved", learned.id, moved)
    session.commit()
    return SaveResult(category_changed=changed, rule_created=created, recategorised=moved)
