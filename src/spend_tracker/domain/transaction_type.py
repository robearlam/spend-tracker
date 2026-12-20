"""What kind of money movement a transaction is. The sign lives here, not in the amount."""

from enum import StrEnum


class TransactionType(StrEnum):
    PURCHASE = "purchase"
    REFUND = "refund"
    REPAYMENT = "repayment"
