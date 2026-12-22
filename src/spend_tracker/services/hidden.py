"""Hidden transactions: kept for duplicate detection and their import, counted nowhere (ADR-011).

Hiding changes only ``hidden``: no check, sweep or rule runs.
"""

import datetime as dt
import logging
import math
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import transactions as queries
from spend_tracker.domain.errors import TransactionNotFoundError
from spend_tracker.domain.merchant import merchant_key
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.services.paging import Pagination, build_pagination
from spend_tracker.services.review import signed_amount

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class HideResult:
    """What one hide changed, worded from the newest of the rows."""

    transaction_ids: tuple[int, ...]  # the ones this call hid, oldest first by (date, id)
    key: str  # the newest hidden row's merchant key
    merchant: str
    description: str  # as printed on the statement
    total_minor: int  # refunds subtracted


@dataclass(frozen=True, slots=True)
class HiddenTransaction:
    id: int
    date: dt.date
    description: str  # as printed on the statement
    amount_minor: int
    type: str
    category_name: str
    colour_index: int


@dataclass(frozen=True, slots=True)
class HiddenList:
    rows: list[HiddenTransaction]
    pagination: Pagination


def list_hidden(session: Session, page: int) -> HiddenList:
    """One page of the hidden transactions of every month, newest first. A page out of range is
    clamped."""
    total = queries.count_hidden(session)
    page_count = max(1, math.ceil(total / TRANSACTIONS_PAGE_SIZE))
    pagination = build_pagination(page, page_count, total, TRANSACTIONS_PAGE_SIZE)
    offset = (pagination.page - 1) * TRANSACTIONS_PAGE_SIZE
    rows = [
        HiddenTransaction(
            id=record.id,
            date=record.date,
            description=record.description,
            amount_minor=record.amount_minor,
            type=record.type,
            category_name=record.category_name,
            colour_index=record.colour_index,
        )
        for record in queries.hidden_page(session, TRANSACTIONS_PAGE_SIZE, offset)
    ]
    return HiddenList(rows=rows, pagination=pagination)


def hide_rows(session: Session, ids: list[int]) -> HideResult:
    """Hide those of ``ids`` that are visible. One commit.

    Raises ``TransactionNotFoundError``, changing nothing, when none of them is."""
    rows = queries.hide_transactions(session, ids)
    if not rows:
        raise TransactionNotFoundError
    newest = rows[-1]
    result = HideResult(
        transaction_ids=tuple(row.id for row in rows),
        key=merchant_key(newest.merchant),
        merchant=newest.merchant,
        description=newest.description,
        total_minor=sum(signed_amount(row.amount_minor, row.type) for row in rows),
    )
    session.commit()
    logger.info("Transactions hidden: %d", len(rows))
    return result


def hide(session: Session, ids: list[int]) -> int:
    """``hide_rows`` for a caller that only needs how many."""
    return len(hide_rows(session, ids).transaction_ids)


def unhide(session: Session, ids: list[int]) -> int:
    """Unhide those of ``ids`` that are hidden; how many. One commit.

    Raises ``TransactionNotFoundError``, changing nothing, when none of them is."""
    count = queries.unhide_transactions(session, ids)
    if not count:
        raise TransactionNotFoundError
    session.commit()
    logger.info("Transactions unhidden: %d", count)
    return count
