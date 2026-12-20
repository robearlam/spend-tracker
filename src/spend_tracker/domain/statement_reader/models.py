"""Plain data shapes of the statement reader: what the extractor hands over and what comes out."""

import datetime
from dataclasses import dataclass, field
from enum import StrEnum

from spend_tracker.domain.transaction_type import TransactionType


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    number: int
    lines: list[str]
    tables: list[list[list[str]]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    pages: list[ExtractedPage]


class DateChoice(StrEnum):
    """Which of two dates on a line is the transaction date."""

    EARLIER = "earlier"
    LATER = "later"


class CreditNotation(StrEnum):
    CR = "cr"
    LEADING_MINUS = "leading_minus"
    TRAILING_MINUS = "trailing_minus"
    PARENTHESES = "parentheses"


@dataclass(frozen=True, slots=True)
class LayoutOverride:
    date_choice: DateChoice | None = None
    has_balance_column: bool | None = None


@dataclass(frozen=True, slots=True)
class ReaderOptions:
    date_format: str
    currency: str
    layout_override: LayoutOverride | None = None


@dataclass(frozen=True, slots=True)
class ReadTransaction:
    date: datetime.date
    alternate_date: datetime.date | None
    description: str
    amount_minor: int
    type: TransactionType


@dataclass(frozen=True, slots=True)
class UnreadableLine:
    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class StatementPeriod:
    start: datetime.date
    end: datetime.date


@dataclass(frozen=True, slots=True)
class StatementTotals:
    purchases_minor: int | None
    credits_minor: int | None


@dataclass(frozen=True, slots=True)
class Interpretation:
    date_column: DateChoice
    two_dates_seen: bool
    balance_column_found: bool
    credit_notations: tuple[CreditNotation, ...]


@dataclass(frozen=True, slots=True)
class StatementReadResult:
    transactions: list[ReadTransaction]
    unreadable: list[UnreadableLine]
    period: StatementPeriod | None
    totals: StatementTotals
    interpretation: Interpretation
    layout_signature: str | None
