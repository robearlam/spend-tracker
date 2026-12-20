"""Transaction aggregates, computed in SQL over the integer ``*_minor`` columns."""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Transaction
from spend_tracker.domain.transaction_type import TransactionType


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
