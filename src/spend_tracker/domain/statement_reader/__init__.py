"""The rule-based statement reader (ADR-008): pure data in, pure data out."""

from spend_tracker.domain.statement_reader.layout import is_header_line, layout_signature
from spend_tracker.domain.statement_reader.models import (
    CreditNotation,
    DateChoice,
    ExtractedDocument,
    ExtractedPage,
    Interpretation,
    LayoutOverride,
    ReaderOptions,
    ReadTransaction,
    StatementPeriod,
    StatementReadResult,
    StatementTotals,
    UnreadableLine,
)
from spend_tracker.domain.statement_reader.reader import read_statement
from spend_tracker.domain.statement_reader.totals import TotalsMismatch, check_totals

__all__ = [
    "CreditNotation",
    "DateChoice",
    "ExtractedDocument",
    "ExtractedPage",
    "Interpretation",
    "LayoutOverride",
    "ReadTransaction",
    "ReaderOptions",
    "StatementPeriod",
    "StatementReadResult",
    "StatementTotals",
    "TotalsMismatch",
    "UnreadableLine",
    "check_totals",
    "is_header_line",
    "layout_signature",
    "read_statement",
]
