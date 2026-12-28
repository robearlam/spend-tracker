"""Queries behind the Insights page. Reads only; each narrows by a date range in SQL."""

import datetime as dt
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Transaction
from spend_tracker.db.repositories.visibility import VISIBLE
from spend_tracker.domain.transaction_type import TransactionType


@dataclass(frozen=True, slots=True)
class FeeRow:
    id: int
    date: dt.date
    description: str  # the printed (original) description
    amount_minor: int
    type: str


@dataclass(frozen=True, slots=True)
class SpendRow:
    id: int
    date: dt.date
    description: str  # the printed (original) description
    amount_minor: int
    type: str
    category_id: int
    merchant: str


def merchant_spend_by_month(
    session: Session, first: dt.date, after: dt.date
) -> list[tuple[str, str, int]]:
    """``(YYYY-MM, merchant, spend)``: purchases minus refunds per month and merchant in
    ``[first, after)``. Repayments never count."""
    month = func.strftime("%Y-%m", Transaction.date)
    spend = func.sum(
        case(
            (Transaction.type == TransactionType.PURCHASE, Transaction.amount_minor),
            else_=-Transaction.amount_minor,
        )
    )
    rows = session.execute(
        select(month, Transaction.merchant, spend)
        .where(
            and_(Transaction.date >= first, Transaction.date < after),
            Transaction.type.in_((TransactionType.PURCHASE, TransactionType.REFUND)),
            VISIBLE,
        )
        .group_by(month, Transaction.merchant)
    )
    return [(str(row[0]), str(row[1]), int(row[2])) for row in rows]


def category_merchant_spend_by_month(
    session: Session, first: dt.date, after: dt.date, category_ids: Collection[int]
) -> list[tuple[str, int, str, int]]:
    """``(YYYY-MM, category_id, merchant, spend)``: as ``merchant_spend_by_month``, split by
    category and limited to ``category_ids``."""
    month = func.strftime("%Y-%m", Transaction.date)
    spend = func.sum(
        case(
            (Transaction.type == TransactionType.PURCHASE, Transaction.amount_minor),
            else_=-Transaction.amount_minor,
        )
    )
    rows = session.execute(
        select(month, Transaction.category_id, Transaction.merchant, spend)
        .where(
            and_(Transaction.date >= first, Transaction.date < after),
            Transaction.type.in_((TransactionType.PURCHASE, TransactionType.REFUND)),
            Transaction.category_id.in_(category_ids),
            VISIBLE,
        )
        .group_by(month, Transaction.category_id, Transaction.merchant)
    )
    return [(str(row[0]), int(row[1]), str(row[2]), int(row[3])) for row in rows]


def month_spending(session: Session, first: dt.date, after: dt.date) -> list[SpendRow]:
    """The purchases and refunds in ``[first, after)``, oldest first."""
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.original_description,
            Transaction.amount_minor,
            Transaction.type,
            Transaction.category_id,
            Transaction.merchant,
        )
        .where(
            and_(Transaction.date >= first, Transaction.date < after),
            Transaction.type.in_((TransactionType.PURCHASE, TransactionType.REFUND)),
            VISIBLE,
        )
        .order_by(Transaction.date, Transaction.id)
    )
    return [
        SpendRow(
            id=int(row[0]),
            date=row[1],
            description=str(row[2]),
            amount_minor=int(row[3]),
            type=str(row[4]),
            category_id=int(row[5]),
            merchant=str(row[6]),
        )
        for row in rows
    ]


@dataclass(frozen=True, slots=True)
class ChargeRow:
    id: int
    date: dt.date
    description: str  # the printed (original) description
    amount_minor: int
    category_id: int
    merchant: str


def recurring_candidate_charges(
    session: Session, first: dt.date, after: dt.date, selected_first: dt.date
) -> list[ChargeRow]:
    """Purchases in ``[first, after)`` of the merchants that have a purchase in the month that
    starts at ``selected_first`` (and ends at ``after``), oldest first."""
    billed_in_month = (
        select(Transaction.merchant)
        .where(
            and_(Transaction.date >= selected_first, Transaction.date < after),
            Transaction.type == TransactionType.PURCHASE,
            VISIBLE,
        )
        .distinct()
    )
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.original_description,
            Transaction.amount_minor,
            Transaction.category_id,
            Transaction.merchant,
        )
        .where(
            and_(Transaction.date >= first, Transaction.date < after),
            Transaction.type == TransactionType.PURCHASE,
            Transaction.merchant.in_(billed_in_month),
            VISIBLE,
        )
        .order_by(Transaction.date, Transaction.id)
    )
    return [
        ChargeRow(
            id=int(row[0]),
            date=row[1],
            description=str(row[2]),
            amount_minor=int(row[3]),
            category_id=int(row[4]),
            merchant=str(row[5]),
        )
        for row in rows
    ]


def first_purchase_dates(
    session: Session, selected_first: dt.date, after: dt.date
) -> dict[str, dt.date]:
    """Each merchant's first purchase date (over all history up to ``after``), for the merchants
    with a purchase in the month ``[selected_first, after)``."""
    billed_in_month = (
        select(Transaction.merchant)
        .where(
            and_(Transaction.date >= selected_first, Transaction.date < after),
            Transaction.type == TransactionType.PURCHASE,
            VISIBLE,
        )
        .distinct()
    )
    rows = session.execute(
        select(Transaction.merchant, func.min(Transaction.date))
        .where(
            Transaction.date < after,
            Transaction.type == TransactionType.PURCHASE,
            Transaction.merchant.in_(billed_in_month),
            VISIBLE,
        )
        .group_by(Transaction.merchant)
    )
    return {str(row[0]): row[1] for row in rows}


def months_with_data_until(session: Session, after: dt.date) -> int:
    """How many distinct calendar months before ``after`` (exclusive) hold a transaction."""
    month = func.strftime("%Y-%m", Transaction.date)
    count = session.scalar(
        select(func.count(func.distinct(month))).where(Transaction.date < after, VISIBLE)
    )
    return int(count or 0)


def fee_candidates(
    session: Session,
    first: dt.date,
    after: dt.date,
    keywords: Sequence[str],
    fees_category_id: int | None,
) -> list[FeeRow]:
    """Purchases and refunds in ``[first, after)`` that are in the fees category (when it exists)
    or whose printed description holds one of the keywords (case-insensitive), oldest first."""
    matches: list[ColumnElement[bool]] = [
        func.upper(Transaction.original_description).contains(word.upper(), autoescape=True)
        for word in keywords
    ]
    if fees_category_id is not None:
        matches.append(Transaction.category_id == fees_category_id)
    if not matches:
        return []
    rows = session.execute(
        select(
            Transaction.id,
            Transaction.date,
            Transaction.original_description,
            Transaction.amount_minor,
            Transaction.type,
        )
        .where(
            and_(Transaction.date >= first, Transaction.date < after),
            Transaction.type.in_((TransactionType.PURCHASE, TransactionType.REFUND)),
            or_(*matches),
            VISIBLE,
        )
        .order_by(Transaction.date, Transaction.id)
    )
    return [
        FeeRow(
            id=int(row[0]),
            date=row[1],
            description=str(row[2]),
            amount_minor=int(row[3]),
            type=str(row[4]),
        )
        for row in rows
    ]
