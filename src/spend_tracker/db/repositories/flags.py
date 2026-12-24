"""Flag queries: which transactions to flag, the unreviewed list and the counts, all in SQL."""

import datetime as dt
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import (
    ColumnElement,
    CursorResult,
    Select,
    delete,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Flag, Transaction
from spend_tracker.db.repositories.visibility import VISIBLE
from spend_tracker.domain.anomalies import UNCATEGORISED_KEPT, FlagReason
from spend_tracker.domain.categorisation import CategorisedBy
from spend_tracker.domain.transaction_type import TransactionType

_FLAGGABLE = (str(TransactionType.PURCHASE), str(TransactionType.REFUND))


@dataclass(frozen=True, slots=True)
class FlaggedTransaction:
    """A flagged, unreviewed transaction with its category's name and colour."""

    id: int
    date: dt.date
    description: str
    merchant: str
    amount_minor: int
    type: str
    category_name: str
    colour_index: int
    category_id: int
    note: str | None


@dataclass(frozen=True, slots=True)
class FlagRecord:
    transaction_id: int
    code: str
    params: dict[str, int | str]


def uncategorised_ids(session: Session, batch_id: int) -> list[int]:
    """Ids of the batch's purchases and refunds no rule categorised and not yet flagged for it."""
    already = select(Flag.id).where(
        Flag.transaction_id == Transaction.id,
        Flag.code.in_((str(FlagReason.UNCATEGORISED), UNCATEGORISED_KEPT)),
    )
    return list(
        session.scalars(
            select(Transaction.id)
            .where(
                Transaction.import_batch_id == batch_id,
                Transaction.categorised_by == str(CategorisedBy.NONE),
                Transaction.type.in_(_FLAGGABLE),
                ~already.exists(),
                VISIBLE,
            )
            .order_by(Transaction.id)
        )
    )


@dataclass(frozen=True, slots=True)
class BatchPurchase:
    """One purchase of an import batch, with the category its median is taken over."""

    id: int
    date: dt.date
    amount_minor: int
    merchant: str
    category_id: int
    category_name: str


def earliest_transaction_date(session: Session) -> dt.date | None:
    """The earliest date of any visible transaction in the database."""
    return session.scalar(select(func.min(Transaction.date)).where(VISIBLE))


def batch_purchases(session: Session, batch_id: int) -> list[BatchPurchase]:
    """The batch's purchases, oldest first."""
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.amount_minor,
            Transaction.merchant,
            Transaction.category_id,
            Category.name,
        )
        .join(Category, Category.id == Transaction.category_id)
        .where(
            Transaction.import_batch_id == batch_id,
            Transaction.type == str(TransactionType.PURCHASE),
            VISIBLE,
        )
        .order_by(Transaction.date, Transaction.id)
    )
    return [BatchPurchase(*row) for row in rows]


def category_purchase_history(
    session: Session, category_ids: list[int], start: dt.date, end: dt.date
) -> dict[int, list[tuple[dt.date, int]]]:
    """Purchases of these categories dated ``start`` to ``end``, per category, oldest first."""
    history: dict[int, list[tuple[dt.date, int]]] = {}
    if not category_ids:
        return history
    rows = session.execute(
        select(Transaction.category_id, Transaction.date, Transaction.amount_minor)
        .where(
            Transaction.category_id.in_(category_ids),
            Transaction.type == str(TransactionType.PURCHASE),
            Transaction.date >= start,
            Transaction.date <= end,
            VISIBLE,
        )
        .order_by(Transaction.category_id, Transaction.date)
    )
    for category_id, day, amount in rows:
        history.setdefault(category_id, []).append((day, amount))
    return history


def first_positions(
    session: Session, batch_id: int, min_amount_minor: int
) -> dict[str, tuple[dt.date, int]]:
    """For each merchant the batch paid over ``min_amount_minor``: its lowest ``(date, id)``
    over every row of that merchant in the database."""
    merchants = select(Transaction.merchant).where(
        Transaction.import_batch_id == batch_id,
        Transaction.type == str(TransactionType.PURCHASE),
        Transaction.amount_minor > min_amount_minor,
        VISIBLE,
    )
    first_day = (
        select(Transaction.merchant, func.min(Transaction.date).label("first_date"))
        .where(Transaction.merchant.in_(merchants), VISIBLE)
        .group_by(Transaction.merchant)
        .subquery()
    )
    rows = session.execute(
        select(Transaction.merchant, Transaction.date, func.min(Transaction.id))
        .join(
            first_day,
            (first_day.c.merchant == Transaction.merchant)
            & (first_day.c.first_date == Transaction.date),
        )
        .where(VISIBLE)
        .group_by(Transaction.merchant, Transaction.date)
    )
    return {merchant: (day, id_) for merchant, day, id_ in rows}


def merchant_purchase_history(
    session: Session, batch_id: int
) -> dict[str, list[tuple[dt.date, int, int]]]:
    """Every purchase of each merchant the batch paid, as ``(date, id, amount_minor)`` per
    merchant, oldest first by ``(date, id)``. The batch's own rows are included."""
    merchants = select(Transaction.merchant).where(
        Transaction.import_batch_id == batch_id,
        Transaction.type == str(TransactionType.PURCHASE),
        VISIBLE,
    )
    rows = session.execute(
        select(Transaction.merchant, Transaction.date, Transaction.id, Transaction.amount_minor)
        .where(
            Transaction.merchant.in_(merchants),
            Transaction.type == str(TransactionType.PURCHASE),
            VISIBLE,
        )
        .order_by(Transaction.merchant, Transaction.date, Transaction.id)
    )
    history: dict[str, list[tuple[dt.date, int, int]]] = {}
    for merchant, day, id_, amount in rows:
        history.setdefault(merchant, []).append((day, id_, amount))
    return history


def flagged_pairs(session: Session, batch_id: int) -> set[tuple[int, str]]:
    """The ``(transaction id, code)`` pairs the batch's transactions already carry."""
    rows = session.execute(
        select(Flag.transaction_id, Flag.code)
        .join(Transaction, Transaction.id == Flag.transaction_id)
        .where(Transaction.import_batch_id == batch_id)
    )
    return {(tx_id, code) for tx_id, code in rows}


def add_flags(
    session: Session,
    transaction_ids: list[int],
    code: str,
    params: dict[str, int | str],
    created_at: dt.datetime,
) -> None:
    """Insert one flag per transaction, in one statement."""
    if not transaction_ids:
        return
    session.execute(
        insert(Flag),
        [
            {"transaction_id": id_, "code": code, "params": params, "created_at": created_at}
            for id_ in transaction_ids
        ],
    )


def clear_resolved_uncategorised(session: Session) -> int:
    """Delete every "couldn't categorise" flag whose transaction now has a category; how many.

    One statement. A flag on a transaction still uncategorised, and any other flag code, stays.
    Does not commit."""
    resolved = select(Transaction.id).where(Transaction.categorised_by != str(CategorisedBy.NONE))
    result = session.execute(
        delete(Flag).where(Flag.code == "uncategorised", Flag.transaction_id.in_(resolved))
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def keep_uncategorised(session: Session, ids: list[int]) -> None:
    """Make these transactions' "couldn't categorise" flags survive the sweep of resolved ones.

    One statement. Does not commit."""
    session.execute(
        update(Flag)
        .where(Flag.code == str(FlagReason.UNCATEGORISED), Flag.transaction_id.in_(ids))
        .values(code=UNCATEGORISED_KEPT)
    )


def unreview(session: Session, ids: list[int]) -> int:
    """Mark those of these transactions that are reviewed as not reviewed; how many.

    One statement. Does not commit."""
    result = session.execute(
        update(Transaction)
        .where(Transaction.id.in_(ids), Transaction.reviewed.is_(True), VISIBLE)
        .values(reviewed=False)
    )
    return int(cast("CursorResult[Any]", result).rowcount)


def delete_for_transaction(session: Session, transaction_id: int) -> int:
    """Delete every flag of one transaction; how many. Does not commit."""
    result = session.execute(delete(Flag).where(Flag.transaction_id == transaction_id))
    return int(cast("CursorResult[Any]", result).rowcount)


def _is_open() -> tuple[ColumnElement[bool], ColumnElement[bool], ColumnElement[bool]]:
    """The conditions of an "open" transaction: visible, flagged and not reviewed."""
    return (
        VISIBLE,
        Transaction.reviewed.is_(False),
        Transaction.id.in_(select(Flag.transaction_id)),
    )


def open_card_count(session: Session) -> int:
    """How many review cards there are: one per merchant with an open transaction."""
    key = func.st_key(Transaction.merchant)
    return session.scalar(select(func.count(func.distinct(key))).where(*_is_open())) or 0


def open_card_keys(
    session: Session, limit: int, offset: int, before: tuple[dt.date, int] | None = None
) -> list[str]:
    """One page of merchant keys, ordered by each merchant's newest open ``(date, id)``. With
    ``before``, only the merchants whose newest open ``(date, id)`` is strictly below it."""
    key = func.st_key(Transaction.merchant)
    ranked = (
        select(
            key.label("key"),
            Transaction.date.label("date"),
            Transaction.id.label("id"),
            func.row_number()
            .over(partition_by=key, order_by=(Transaction.date.desc(), Transaction.id.desc()))
            .label("position"),
        )
        .where(*_is_open())
        .subquery()
    )
    newest = select(ranked.c.key).where(ranked.c.position == 1)
    if before is not None:
        day, transaction_id = before
        newest = newest.where(
            (ranked.c.date < day) | ((ranked.c.date == day) & (ranked.c.id < transaction_id))
        )
    return list(
        session.scalars(
            newest.order_by(ranked.c.date.desc(), ranked.c.id.desc()).limit(limit).offset(offset)
        )
    )


@dataclass(frozen=True, slots=True)
class OpenRow:
    """What comparing cards needs of one open transaction."""

    id: int
    merchant: str
    category_id: int
    date: dt.date


def open_rows(session: Session, keys: list[str] | None = None) -> list[OpenRow]:
    """Every open transaction (of these merchant keys, when given), oldest first by
    ``(date, id)``."""
    statement = (
        select(Transaction.id, Transaction.merchant, Transaction.category_id, Transaction.date)
        .where(*_is_open())
        .order_by(Transaction.date, Transaction.id)
    )
    if keys is not None:
        statement = statement.where(func.st_key(Transaction.merchant).in_(keys))
    return [OpenRow(*row) for row in session.execute(statement)]


def open_members(session: Session, keys: list[str]) -> list[FlaggedTransaction]:
    """Every open transaction of these merchant keys, oldest first by ``(date, id)``."""
    rows = session.execute(
        _flagged_select()
        .where(*_is_open(), func.st_key(Transaction.merchant).in_(keys))
        .order_by(Transaction.date, Transaction.id)
    )
    return [FlaggedTransaction(*row) for row in rows]


def open_transactions(session: Session, ids: list[int]) -> list[Transaction]:
    """Those of these transactions that are open, oldest first by ``(date, id)``."""
    return list(
        session.scalars(
            select(Transaction)
            .where(Transaction.id.in_(ids), *_is_open())
            .order_by(Transaction.date, Transaction.id)
        )
    )


def unreviewed_count(session: Session) -> int:
    """How many distinct transactions have a flag and are not reviewed."""
    return (
        session.scalar(
            select(func.count(func.distinct(Flag.transaction_id)))
            .join(Transaction, Transaction.id == Flag.transaction_id)
            .where(Transaction.reviewed.is_(False), VISIBLE)
        )
        or 0
    )


def _flagged_select() -> Select[*tuple[Any, ...]]:
    return select(
        Transaction.id,
        Transaction.date,
        Transaction.original_description,
        Transaction.merchant,
        Transaction.amount_minor,
        Transaction.type,
        Category.name,
        Category.colour_index,
        Transaction.category_id,
        Transaction.note,
    ).join(Category, Category.id == Transaction.category_id)


def flagged_transaction(
    session: Session, transaction_id: int, *, reviewed: bool
) -> Transaction | None:
    """The transaction with this id when it carries a flag and its ``reviewed`` matches."""
    return session.scalars(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.reviewed.is_(reviewed),
            Transaction.id.in_(select(Flag.transaction_id)),
            VISIBLE,
        )
    ).first()


def flags_for(session: Session, transaction_ids: list[int]) -> list[FlagRecord]:
    """Every flag of these transactions, oldest first."""
    if not transaction_ids:
        return []
    rows = session.execute(
        select(Flag.transaction_id, Flag.code, Flag.params)
        .where(Flag.transaction_id.in_(transaction_ids))
        .order_by(Flag.id)
    )
    return [FlagRecord(tx_id, code, params) for tx_id, code, params in rows]


def batch_code_counts(session: Session, batch_id: int) -> list[tuple[str, int]]:
    """How many flags of each code the batch's transactions carry."""
    rows = session.execute(
        select(Flag.code, func.count())
        .join(Transaction, Transaction.id == Flag.transaction_id)
        .where(Transaction.import_batch_id == batch_id, VISIBLE)
        .group_by(Flag.code)
    )
    return [(code, count) for code, count in rows]


def batch_flagged_total(session: Session, batch_id: int) -> int:
    """How many distinct transactions of the batch carry any flag, kept ones aside."""
    return (
        session.scalar(
            select(func.count(func.distinct(Flag.transaction_id)))
            .join(Transaction, Transaction.id == Flag.transaction_id)
            .where(
                Transaction.import_batch_id == batch_id,
                Flag.code != UNCATEGORISED_KEPT,
                VISIBLE,
            )
        )
        or 0
    )
