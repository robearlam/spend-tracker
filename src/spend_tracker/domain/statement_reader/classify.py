"""Which kind of transaction a line is."""

from spend_tracker.domain.thresholds import REPAYMENT_KEYWORD
from spend_tracker.domain.transaction_type import TransactionType


def classify(description: str, *, is_credit: bool) -> TransactionType:
    if not is_credit:
        return TransactionType.PURCHASE
    if REPAYMENT_KEYWORD in description.upper():
        return TransactionType.REPAYMENT
    return TransactionType.REFUND
