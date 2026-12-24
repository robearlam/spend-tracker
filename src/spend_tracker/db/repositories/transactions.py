"""Transaction aggregates, computed in SQL over the integer ``*_minor`` columns."""

import datetime as dt
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, and_, case, delete, func, or_, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session

from spend_tracker.db.models import Category, Transaction
from spend_tracker.db.repositories.visibility import HIDDEN, VISIBLE
from spend_tracker.domain.categorisation import normalise_text
from spend_tracker.domain.export import ExportTransaction
from spend_tracker.domain.transaction_type import TransactionType

_UPDATE_CHUNK = 500  # ids per UPDATE, well under SQLite's bound-variable limit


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


@dataclass(frozen=True, slots=True)
class HiddenRow:
    """One transaction a hide changed."""

    id: int
    date: dt.date
    description: str  # as printed on the statement
    merchant: str
    amount_minor: int
    type: str


def _contains(column: InstrumentedAttribute[str], text: str) -> ColumnElement[bool]:
    """The column holds ``text``, compared by ``normalise_text`` on both sides (the same key the
    categoriser uses, so non-ASCII letters fold too). ``%`` and ``_`` stand for themselves."""
    return func.instr(func.st_key(column), normalise_text(text)) > 0


def _conditions(filters: TransactionFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [VISIBLE]
    if filters.date_range is not None:
        first, after = filters.date_range
        conditions.append(and_(Transaction.date >= first, Transaction.date < after))
    if filters.search and normalise_text(filters.search):
        conditions.append(
            or_(
                _contains(Transaction.original_description, filters.search),
                _contains(Transaction.merchant, filters.search),
            )
        )
    if filters.category_id is not None:
        conditions.append(Transaction.category_id == filters.category_id)
    if filters.kind is not None:
        conditions.append(Transaction.type == filters.kind)
    return conditions


def month_range(session: Session) -> tuple[dt.date, dt.date] | None:
    """The earliest and latest transaction dates, or None when there are no transactions."""
    row = session.execute(
        select(func.min(Transaction.date), func.max(Transaction.date)).where(VISIBLE)
    ).one()
    if row[0] is None or row[1] is None:
        return None
    return row[0], row[1]


def latest_date_before(session: Session, before: dt.date) -> dt.date | None:
    """The latest transaction date earlier than ``before``, or None when there is none."""
    return session.scalar(
        select(func.max(Transaction.date)).where(VISIBLE, Transaction.date < before)
    )


def list_page(
    session: Session, filters: TransactionFilters, limit: int, offset: int
) -> list[TransactionRecord]:
    """One page of the filtered transactions: newest date first, then newest id first."""
    return _records(session, _conditions(filters), limit, offset)


def hidden_page(session: Session, limit: int, offset: int) -> list[TransactionRecord]:
    """One page of the hidden transactions of every month, newest date then newest id first."""
    return _records(session, [HIDDEN], limit, offset)


def count_hidden(session: Session) -> int:
    """How many transactions are hidden."""
    return int(session.scalar(select(func.count(Transaction.id)).where(HIDDEN)) or 0)


def _records(
    session: Session, conditions: list[ColumnElement[bool]], limit: int, offset: int
) -> list[TransactionRecord]:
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
        .where(*conditions)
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


def recategorise_candidates(
    session: Session, *, kind: str, value: str, other_id: int, exclude_id: int | None
) -> list[tuple[int, str, str, str]]:
    """``(id, original_description, merchant, type)`` of the transactions a learned rule may move.

    Never the excluded id, a repayment, or a transaction the user categorised by hand; only ones
    still unreviewed or in Other. ``kind`` is ``merchant`` (the merchant equals ``value``) or
    ``keyword`` (the printed description contains it), both compared by ``normalise_text``. These
    are only candidates: whether another rule owns one is for the categoriser to say.
    """
    conditions: list[ColumnElement[bool]] = [
        Transaction.type != TransactionType.REPAYMENT,
        Transaction.categorised_by != "user",
        or_(Transaction.reviewed.is_(False), Transaction.category_id == other_id),
    ]
    if exclude_id is not None:
        conditions.append(Transaction.id != exclude_id)
    key = normalise_text(value)
    if not key:
        return []
    if kind == "merchant":
        conditions.append(func.st_key(Transaction.merchant) == key)
    else:
        conditions.append(_contains(Transaction.original_description, value))
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.original_description,
            Transaction.merchant,
            Transaction.type,
        )
        .where(*conditions)
        .order_by(Transaction.id)
    )
    return [(int(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in rows]


def set_categories(session: Session, ids: list[int], category_id: int) -> None:
    """Put these transactions into ``category_id``, marked as categorised by a learned rule."""
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        session.execute(
            update(Transaction)
            .where(Transaction.id.in_(chunk))
            .values(category_id=category_id, categorised_by="learned")
        )


def matching_rows(session: Session, filters: TransactionFilters) -> list[tuple[int, str, int]]:
    """``(id, type, category_id)`` of every transaction the list would show for ``filters``."""
    rows = session.execute(
        select(Transaction.id, Transaction.type, Transaction.category_id).where(
            *_conditions(filters)
        )
    )
    return [(int(row[0]), str(row[1]), int(row[2])) for row in rows]


def visible_rows(session: Session, ids: list[int]) -> list[tuple[int, str, int]]:
    """``(id, type, category_id)`` of those of these transactions that are visible."""
    found: list[tuple[int, str, int]] = []
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        rows = session.execute(
            select(Transaction.id, Transaction.type, Transaction.category_id).where(
                Transaction.id.in_(chunk), VISIBLE
            )
        )
        found.extend((int(row[0]), str(row[1]), int(row[2])) for row in rows)
    return found


def set_categories_by_user(session: Session, ids: list[int], category_id: int) -> None:
    """Put these visible transactions into ``category_id``, marked as the user's own choice.
    Does not commit."""
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        session.execute(
            update(Transaction)
            .where(Transaction.id.in_(chunk), VISIBLE)
            .values(category_id=category_id, categorised_by="user")
        )


def move_category(session: Session, from_id: int, to_id: int) -> int:
    """Put every transaction of one category (repayments too) into another; how many moved.

    Their ``categorised_by`` stays as it was: only where they sit changes."""
    result = session.execute(
        update(Transaction).where(Transaction.category_id == from_id).values(category_id=to_id)
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def get_transaction(session: Session, transaction_id: int) -> Transaction | None:
    """The visible transaction with this id (any type), or None."""
    return session.scalars(
        select(Transaction).where(Transaction.id == transaction_id, VISIBLE)
    ).first()


def hide_transactions(session: Session, ids: list[int]) -> list[HiddenRow]:
    """Hide those of these transactions that are visible; the rows changed, oldest first by
    ``(date, id)``. Does not commit."""
    changed: list[HiddenRow] = []
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        rows = session.execute(
            update(Transaction)
            .where(Transaction.id.in_(chunk), VISIBLE)
            .values(hidden=True)
            .returning(
                Transaction.id,
                Transaction.date,
                Transaction.original_description,
                Transaction.merchant,
                Transaction.amount_minor,
                Transaction.type,
            )
        )
        changed.extend(
            HiddenRow(
                id=row[0],
                date=row[1],
                description=row[2],
                merchant=row[3],
                amount_minor=row[4],
                type=row[5],
            )
            for row in rows
        )
    return sorted(changed, key=lambda row: (row.date, row.id))


def unhide_transactions(session: Session, ids: list[int]) -> int:
    """Unhide those of these transactions that are hidden; how many. Does not commit."""
    unhidden = 0
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        result = session.execute(
            update(Transaction).where(Transaction.id.in_(chunk), HIDDEN).values(hidden=False)
        )
        unhidden += int(cast("CursorResult[Any]", result).rowcount)
    return unhidden


def delete_visible(session: Session, ids: list[int]) -> int:
    """Delete those of these transactions that are visible; how many. Their flags go by the
    foreign key cascade. Does not commit."""
    deleted = 0
    for start in range(0, len(ids), _UPDATE_CHUNK):
        chunk = ids[start : start + _UPDATE_CHUNK]
        result = session.execute(delete(Transaction).where(Transaction.id.in_(chunk), VISIBLE))
        deleted += int(cast("CursorResult[Any]", result).rowcount)
    return deleted


def delete_transaction(session: Session, transaction: Transaction) -> None:
    session.delete(transaction)
    session.flush()


def newest_editable_id(session: Session) -> int | None:
    """The id of the newest transaction that has a category to pick (not a repayment), or None."""
    return session.scalar(
        select(Transaction.id)
        .where(Transaction.type != TransactionType.REPAYMENT, VISIBLE)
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
        .where(VISIBLE)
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
            VISIBLE,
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
            VISIBLE,
        )
    )
    return int(total or 0)
