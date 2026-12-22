"""Hidden transactions: kept for duplicate detection and their import, counted nowhere (ADR-011).

Hiding changes only ``hidden``: no check, sweep or rule runs.
"""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import transactions as queries
from spend_tracker.domain.errors import TransactionNotFoundError
from spend_tracker.domain.merchant import merchant_key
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
