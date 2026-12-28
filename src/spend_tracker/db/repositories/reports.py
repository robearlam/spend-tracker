"""Spend aggregates for the dashboard, computed in SQL over the effective transaction columns.

Spend is purchases minus refunds; repayments are money paid to the card and never count. Every
query narrows by a ``date >= first AND date < after`` range on the raw column, so the date indexes
are used; ``strftime`` appears only in SELECT, GROUP BY and HAVING. ``regular_merchants`` alone
takes an inclusive last day, so that it can end on the last day there is.
"""

import datetime as dt

from sqlalchemy import ColumnElement, and_, case, func, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Transaction
from spend_tracker.db.repositories.visibility import VISIBLE
from spend_tracker.domain.report_buckets import BarUnit
from spend_tracker.domain.transaction_type import TransactionType

_SPENDING = (TransactionType.PURCHASE, TransactionType.REFUND)

_SPEND = case(
    (Transaction.type == TransactionType.PURCHASE, Transaction.amount_minor),
    else_=-Transaction.amount_minor,
)


def _in_range(first: dt.date, after: dt.date) -> ColumnElement[bool]:
    return and_(Transaction.date >= first, Transaction.date < after)


def spend_by_month_and_category(
    session: Session, first: dt.date, after: dt.date
) -> list[tuple[str, int, int, int]]:
    """``(YYYY-MM, category_id, spend, how many purchases and refunds)`` for the range."""
    month = func.strftime("%Y-%m", Transaction.date)
    rows = session.execute(
        select(month, Transaction.category_id, func.sum(_SPEND), func.count(Transaction.id))
        .where(_in_range(first, after), Transaction.type.in_(_SPENDING), VISIBLE)
        .group_by(month, Transaction.category_id)
    )
    return [(str(row[0]), int(row[1]), int(row[2]), int(row[3])) for row in rows]


def _spending(first: dt.date, after: dt.date, category_id: int | None) -> list[ColumnElement[bool]]:
    """The visible purchases and refunds of the range, of one category or all of them."""
    conditions = [_in_range(first, after), Transaction.type.in_(_SPENDING), VISIBLE]
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    return conditions


def top_merchants(
    session: Session,
    first: dt.date,
    after: dt.date,
    limit: int,
    category_id: int | None = None,
) -> list[tuple[str, int, int]]:
    """``(merchant, spend, how many purchases and refunds)``, largest spend first, then by name.

    Only merchants with a positive spend in the range are listed.
    """
    spend = func.sum(_SPEND)
    rows = session.execute(
        select(Transaction.merchant, spend, func.count(Transaction.id))
        .where(*_spending(first, after, category_id))
        .group_by(Transaction.merchant)
        .having(spend > 0)
        .order_by(spend.desc(), Transaction.merchant)
        .limit(limit)
    )
    return [(str(row[0]), int(row[1]), int(row[2])) for row in rows]


def spend_and_count(
    session: Session, first: dt.date, after: dt.date, category_id: int | None
) -> tuple[int, int]:
    """The spend of the range and how many purchases and refunds make it, for one category or
    (``category_id`` None) all of them."""
    conditions = [_in_range(first, after), Transaction.type.in_(_SPENDING), VISIBLE]
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    row = session.execute(
        select(func.coalesce(func.sum(_SPEND), 0), func.count(Transaction.id)).where(*conditions)
    ).one()
    return int(row[0]), int(row[1])


_BUCKET_FORMATS = {BarUnit.DAY: "%Y-%m-%d", BarUnit.MONTH: "%Y-%m", BarUnit.YEAR: "%Y"}


def spend_by_bucket_and_key(
    session: Session, first: dt.date, after: dt.date, unit: BarUnit, category_id: int | None
) -> list[tuple[str, int | str, int]]:
    """``(bucket, key, spend)`` for the range. The bucket is the day, month or year as
    ``YYYY-MM-DD``, ``YYYY-MM`` or ``YYYY``. The key is the category id, or with a ``category_id``
    the merchants of that category."""
    bucket = func.strftime(_BUCKET_FORMATS[unit], Transaction.date)
    key = Transaction.category_id if category_id is None else Transaction.merchant
    conditions = [_in_range(first, after), Transaction.type.in_(_SPENDING), VISIBLE]
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    rows = session.execute(
        select(bucket, key, func.sum(_SPEND)).where(*conditions).group_by(bucket, key)
    )
    as_key: type[int] | type[str] = int if category_id is None else str
    return [(str(row[0]), as_key(str(row[1])), int(row[2])) for row in rows]


def spend_and_count_by_key(
    session: Session, first: dt.date, after: dt.date, category_id: int | None
) -> list[tuple[int | str, int, int]]:
    """``(key, spend, how many purchases and refunds)`` for the range. The key is the category id,
    or with a ``category_id`` the merchants of that category."""
    key = Transaction.category_id if category_id is None else Transaction.merchant
    conditions = [_in_range(first, after), Transaction.type.in_(_SPENDING), VISIBLE]
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    rows = session.execute(
        select(key, func.sum(_SPEND), func.count(Transaction.id)).where(*conditions).group_by(key)
    )
    as_key: type[int] | type[str] = int if category_id is None else str
    return [(as_key(str(row[0])), int(row[1]), int(row[2])) for row in rows]


def spend_by_merchant(
    session: Session, first: dt.date, after: dt.date, category_id: int | None
) -> dict[str, int]:
    """Each merchant's spend in the range."""
    rows = session.execute(
        select(Transaction.merchant, func.sum(_SPEND))
        .where(*_spending(first, after, category_id))
        .group_by(Transaction.merchant)
    )
    return {str(row[0]): int(row[1]) for row in rows}


def regular_merchants(session: Session, first: dt.date, last: dt.date, min_months: int) -> set[str]:
    """The merchants with a purchase in at least ``min_months`` different calendar months from
    ``first`` to ``last``, both included. All categories count."""
    months = func.count(func.distinct(func.strftime("%Y-%m", Transaction.date)))
    rows = session.scalars(
        select(Transaction.merchant)
        .where(
            Transaction.date >= first,
            Transaction.date <= last,
            Transaction.type == TransactionType.PURCHASE,
            VISIBLE,
        )
        .group_by(Transaction.merchant)
        .having(months >= min_months)
    )
    return set(rows)


def biggest_purchases(
    session: Session, first: dt.date, after: dt.date, category_id: int | None, limit: int
) -> list[tuple[dt.date, str, int, int]]:
    """``(date, description as printed, category id, amount)`` of the largest purchases, then the
    newest. Refunds and repayments are not purchases."""
    rows = session.execute(
        select(
            Transaction.date,
            Transaction.original_description,
            Transaction.category_id,
            Transaction.amount_minor,
        )
        .where(
            *_spending(first, after, category_id),
            Transaction.type == TransactionType.PURCHASE,
        )
        .order_by(Transaction.amount_minor.desc(), Transaction.date.desc(), Transaction.id.desc())
        .limit(limit)
    )
    return [(row[0], str(row[1]), int(row[2]), int(row[3])) for row in rows]


def merchant_transactions(
    session: Session,
    first: dt.date,
    after: dt.date,
    category_id: int | None,
    merchant: str,
    limit: int,
    offset: int,
) -> list[tuple[dt.date, str, str, int]]:
    """``(date, description as printed, type, amount)`` of a merchant's purchases and refunds,
    newest first."""
    rows = session.execute(
        select(
            Transaction.date,
            Transaction.original_description,
            Transaction.type,
            Transaction.amount_minor,
        )
        .where(*_spending(first, after, category_id), Transaction.merchant == merchant)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [(row[0], str(row[1]), str(row[2]), int(row[3])) for row in rows]


def month_counts(session: Session, first: dt.date, after: dt.date) -> tuple[int, int]:
    """How many transactions the range holds, and how many of them are repayments."""
    repayments = func.coalesce(
        func.sum(case((Transaction.type == TransactionType.REPAYMENT, 1), else_=0)), 0
    )
    row = session.execute(
        select(func.count(Transaction.id), repayments).where(_in_range(first, after), VISIBLE)
    ).one()
    return int(row[0]), int(row[1])
