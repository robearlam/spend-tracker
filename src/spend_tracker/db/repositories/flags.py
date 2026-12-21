"""Flag queries: which transactions to flag, the unreviewed list and the counts, all in SQL."""

import datetime as dt
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import CursorResult, Select, delete, func, insert, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Flag, Transaction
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
        Flag.transaction_id == Transaction.id, Flag.code == "uncategorised"
    )
    return list(
        session.scalars(
            select(Transaction.id)
            .where(
                Transaction.import_batch_id == batch_id,
                Transaction.categorised_by == str(CategorisedBy.NONE),
                Transaction.type.in_(_FLAGGABLE),
                ~already.exists(),
            )
            .order_by(Transaction.id)
        )
    )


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


def unreviewed_count(session: Session) -> int:
    """How many distinct transactions have a flag and are not reviewed."""
    return (
        session.scalar(
            select(func.count(func.distinct(Flag.transaction_id)))
            .join(Transaction, Transaction.id == Flag.transaction_id)
            .where(Transaction.reviewed.is_(False))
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


def unreviewed_page(session: Session, limit: int, offset: int) -> list[FlaggedTransaction]:
    """One page of flagged, unreviewed transactions, newest first."""
    flagged = select(Flag.transaction_id)
    rows = session.execute(
        _flagged_select()
        .where(Transaction.reviewed.is_(False), Transaction.id.in_(flagged))
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [FlaggedTransaction(*row) for row in rows]


def unreviewed_one(session: Session, transaction_id: int) -> FlaggedTransaction | None:
    """This transaction as a review card, when it is flagged and not reviewed."""
    row = session.execute(
        _flagged_select().where(
            Transaction.id == transaction_id,
            Transaction.reviewed.is_(False),
            Transaction.id.in_(select(Flag.transaction_id)),
        )
    ).first()
    return FlaggedTransaction(*row) if row is not None else None


def flagged_transaction(
    session: Session, transaction_id: int, *, reviewed: bool
) -> Transaction | None:
    """The transaction with this id when it carries a flag and its ``reviewed`` matches."""
    return session.scalars(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.reviewed.is_(reviewed),
            Transaction.id.in_(select(Flag.transaction_id)),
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
        .where(Transaction.import_batch_id == batch_id)
        .group_by(Flag.code)
    )
    return [(code, count) for code, count in rows]


def batch_flagged_total(session: Session, batch_id: int) -> int:
    """How many distinct transactions of the batch carry any flag."""
    return (
        session.scalar(
            select(func.count(func.distinct(Flag.transaction_id)))
            .join(Transaction, Transaction.id == Flag.transaction_id)
            .where(Transaction.import_batch_id == batch_id)
        )
        or 0
    )
