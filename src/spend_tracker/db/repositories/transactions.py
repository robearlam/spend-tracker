"""Transaction aggregates, computed in SQL over the integer ``*_minor`` columns."""

import datetime as dt
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Transaction
from spend_tracker.domain.export import ExportTransaction
from spend_tracker.domain.transaction_type import TransactionType

_LIKE_ESCAPE = "\\"


@dataclass(frozen=True, slots=True)
class TransactionFilters:
    """What narrows the transactions list. Every part that is set must match (AND)."""

    date_range: tuple[dt.date, dt.date] | None = None  # first day, and the day after the last
    search: str = ""
    category_id: int | None = None
    kind: str | None = None


@dataclass(frozen=True, slots=True)
class TransactionRecord:
    """One listed transaction with its category's name and colour."""

    id: int
    date: dt.date
    description: str
    merchant: str
    amount_minor: int
    type: str
    category_name: str
    colour_index: int
    note: str | None
    edited: bool
    original_date: dt.date
    original_amount_minor: int
    original_type: str


def _like_pattern(term: str) -> str:
    """``term`` as a contains-pattern in which ``%`` and ``_`` stand for themselves."""
    escaped = term.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2).replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _conditions(filters: TransactionFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.date_range is not None:
        first, after = filters.date_range
        conditions.append(and_(Transaction.date >= first, Transaction.date < after))
    if filters.search:
        pattern = _like_pattern(filters.search)
        conditions.append(
            or_(
                Transaction.original_description.ilike(pattern, escape=_LIKE_ESCAPE),
                Transaction.merchant.ilike(pattern, escape=_LIKE_ESCAPE),
            )
        )
    if filters.category_id is not None:
        conditions.append(Transaction.category_id == filters.category_id)
    if filters.kind is not None:
        conditions.append(Transaction.type == filters.kind)
    return conditions


def month_range(session: Session) -> tuple[dt.date, dt.date] | None:
    """The earliest and latest transaction dates, or None when there are no transactions."""
    row = session.execute(select(func.min(Transaction.date), func.max(Transaction.date))).one()
    if row[0] is None or row[1] is None:
        return None
    return row[0], row[1]


def list_page(
    session: Session, filters: TransactionFilters, limit: int, offset: int
) -> list[TransactionRecord]:
    """One page of the filtered transactions: newest date first, then newest id first."""
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.original_description,
            Transaction.merchant,
            Transaction.amount_minor,
            Transaction.type,
            Category.name,
            Category.colour_index,
            Transaction.note,
            Transaction.edited,
            Transaction.original_date,
            Transaction.original_amount_minor,
            Transaction.original_type,
        )
        .join(Category, Category.id == Transaction.category_id)
        .where(*_conditions(filters))
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [
        TransactionRecord(
            id=row[0],
            date=row[1],
            description=row[2],
            merchant=row[3],
            amount_minor=row[4],
            type=row[5],
            category_name=row[6],
            colour_index=row[7],
            note=row[8],
            edited=row[9],
            original_date=row[10],
            original_amount_minor=int(row[11]),
            original_type=row[12],
        )
        for row in rows
    ]


def count_and_spend(session: Session, filters: TransactionFilters) -> tuple[int, int]:
    """How many transactions match and their spend: purchases minus refunds, no repayments."""
    spend = func.coalesce(
        func.sum(
            case(
                (Transaction.type == TransactionType.PURCHASE, Transaction.amount_minor),
                (Transaction.type == TransactionType.REFUND, -Transaction.amount_minor),
                else_=0,
            )
        ),
        0,
    )
    count, total = session.execute(
        select(func.count(Transaction.id), spend).where(*_conditions(filters))
    ).one()
    return int(count), int(total)


def category_counts(session: Session) -> dict[int, int]:
    """How many transactions each category holds (repayments are never categorised: not counted)."""
    rows = session.execute(
        select(Transaction.category_id, func.count(Transaction.id))
        .where(Transaction.type != TransactionType.REPAYMENT)
        .group_by(Transaction.category_id)
    )
    return {int(row[0]): int(row[1]) for row in rows}


def _recategorise_conditions(
    *, kind: str, value: str, other_id: int, exclude_id: int | None
) -> list[ColumnElement[bool]]:
    """Which transactions a learned rule may move. The one place that says so: the dry-run count
    and the update both use it, so the number shown can never differ from the number moved."""
    conditions: list[ColumnElement[bool]] = [
        Transaction.type != TransactionType.REPAYMENT,
        Transaction.categorised_by != "user",
        or_(Transaction.reviewed.is_(False), Transaction.category_id == other_id),
    ]
    if exclude_id is not None:
        conditions.append(Transaction.id != exclude_id)
    if kind == "merchant":
        conditions.append(func.upper(Transaction.merchant) == value)
    else:
        conditions.append(
            Transaction.original_description.ilike(_like_pattern(value), escape=_LIKE_ESCAPE)
        )
    return conditions


def recategorise(
    session: Session,
    *,
    kind: str,
    value: str,
    category_id: int,
    other_id: int,
    exclude_id: int | None,
) -> int:
    """Move the transactions a learned rule matches into ``category_id``; how many moved.

    Never touches the excluded id, a repayment, or a transaction the user categorised by hand.
    Only transactions still unreviewed or in Other move. ``kind`` is ``merchant`` (the merchant
    equals ``value``) or ``keyword`` (the printed description contains it, ignoring case).
    """
    conditions = _recategorise_conditions(
        kind=kind, value=value, other_id=other_id, exclude_id=exclude_id
    )
    result = session.execute(
        update(Transaction)
        .where(*conditions)
        .values(category_id=category_id, categorised_by="learned")
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def count_recategorisable(
    session: Session, *, kind: str, value: str, other_id: int, exclude_id: int | None
) -> int:
    """How many transactions ``recategorise`` would move for these arguments (nothing changes)."""
    conditions = _recategorise_conditions(
        kind=kind, value=value, other_id=other_id, exclude_id=exclude_id
    )
    return int(session.scalar(select(func.count(Transaction.id)).where(*conditions)) or 0)


def move_category(session: Session, from_id: int, to_id: int) -> int:
    """Put every transaction of one category (repayments too) into another; how many moved.

    Their ``categorised_by`` stays as it was: only where they sit changes."""
    result = session.execute(
        update(Transaction).where(Transaction.category_id == from_id).values(category_id=to_id)
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def get_transaction(session: Session, transaction_id: int) -> Transaction | None:
    """The transaction with this id (any type), or None."""
    return session.get(Transaction, transaction_id)


def delete_transaction(session: Session, transaction: Transaction) -> None:
    session.delete(transaction)
    session.flush()


def newest_editable_id(session: Session) -> int | None:
    """The id of the newest transaction that has a category to pick (not a repayment), or None."""
    return session.scalar(
        select(Transaction.id)
        .where(Transaction.type != TransactionType.REPAYMENT)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(1)
    )


def original_row_counts(
    session: Session, first: dt.date, last: dt.date
) -> list[tuple[dt.date, int, str, int]]:
    """``(date, amount, description, how many)`` of stored transactions by their original values.

    Only the ``original_*`` columns are read, so edits never hide a duplicate.
    """
    rows = session.execute(
        select(
            Transaction.original_date,
            Transaction.original_amount_minor,
            Transaction.original_description,
            func.count(Transaction.id),
        )
        .where(Transaction.original_date >= first, Transaction.original_date <= last)
        .group_by(
            Transaction.original_date,
            Transaction.original_amount_minor,
            Transaction.original_description,
        )
    )
    return [(row[0], int(row[1]), str(row[2]), int(row[3])) for row in rows]


def count_for_batch(session: Session, batch_id: int) -> int:
    """How many transactions still belong to one import."""
    return int(
        session.scalar(
            select(func.count(Transaction.id)).where(Transaction.import_batch_id == batch_id)
        )
        or 0
    )


def export_records(session: Session, chunk_size: int) -> Iterator[ExportTransaction]:
    """Every transaction for the CSV export, oldest date first then id, fetched ``chunk_size``
    rows at a time so memory stays flat however many there are."""
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.original_description,
            Transaction.merchant,
            Category.name,
            Transaction.type,
            Transaction.amount_minor,
            Transaction.note,
            Transaction.edited,
            Transaction.original_date,
            Transaction.original_amount_minor,
            Transaction.original_type,
            Transaction.import_batch_id,
        )
        .join(Category, Category.id == Transaction.category_id)
        .order_by(Transaction.date, Transaction.id)
        .execution_options(yield_per=chunk_size)
    )
    for row in rows:
        yield ExportTransaction(
            id=row[0],
            date=row[1],
            description=row[2],
            merchant=row[3],
            category_name=row[4],
            type=row[5],
            amount_minor=row[6],
            note=row[7],
            edited=row[8],
            original_date=row[9],
            original_amount_minor=int(row[10]),
            original_type=row[11],
            import_batch_id=row[12],
        )


def spend_by_month_for_batch(session: Session, batch_id: int) -> list[tuple[str, int]]:
    """``(YYYY-MM, spend)`` for one import, oldest month first.

    Spend is purchases minus refunds, grouped by the calendar month of the transaction date;
    repayments are not spending and never appear here.
    """
    month = func.strftime("%Y-%m", Transaction.date)
    spend = func.sum(
        case(
            (Transaction.type == TransactionType.PURCHASE, Transaction.amount_minor),
            else_=-Transaction.amount_minor,
        )
    )
    rows = session.execute(
        select(month, spend)
        .where(
            Transaction.import_batch_id == batch_id,
            Transaction.type.in_([TransactionType.PURCHASE, TransactionType.REFUND]),
        )
        .group_by(month)
        .order_by(month)
    )
    return [(str(year_month), int(total)) for year_month, total in rows]


def repayments_for_batch(session: Session, batch_id: int) -> int:
    """The total of the repayments in one import (money paid to the card, not spending)."""
    total = session.scalar(
        select(func.sum(Transaction.amount_minor)).where(
            Transaction.import_batch_id == batch_id,
            Transaction.type == TransactionType.REPAYMENT,
        )
    )
    return int(total or 0)
