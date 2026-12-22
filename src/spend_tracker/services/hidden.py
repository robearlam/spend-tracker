"""Hidden transactions: kept for duplicate detection and their import, counted nowhere (ADR-011).

Hiding changes only ``hidden``: no check, sweep or rule runs.
"""

import logging

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import transactions as queries
from spend_tracker.domain.errors import TransactionNotFoundError

logger = logging.getLogger(__name__)


def hide(session: Session, ids: list[int]) -> int:
    """Hide those of ``ids`` that are visible; how many. One commit.

    Raises ``TransactionNotFoundError``, changing nothing, when none of them is."""
    count = queries.hide_transactions(session, ids)
    if not count:
        raise TransactionNotFoundError
    session.commit()
    logger.info("Transactions hidden: %d", count)
    return count
