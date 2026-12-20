"""One text line to one candidate transaction, in ADR-008's order: dates, card digits, amounts."""

import re
from dataclasses import dataclass
from datetime import date

from spend_tracker.domain.statement_reader.amounts import find_money_tokens, is_foreign
from spend_tracker.domain.statement_reader.classify import classify
from spend_tracker.domain.statement_reader.dates import resolve, scan_leading_dates
from spend_tracker.domain.statement_reader.models import (
    CreditNotation,
    DateChoice,
    ReaderOptions,
    ReadTransaction,
    StatementPeriod,
)
from spend_tracker.domain.thresholds import CARD_DIGITS_LENGTH

_CARD_DIGITS = re.compile(rf"[xX*]*\d{{{CARD_DIGITS_LENGTH}}}(?=\s)")


@dataclass(frozen=True, slots=True)
class ParsedLine:
    transaction: ReadTransaction
    amount_count: int
    two_dates: bool
    notations: tuple[CreditNotation, ...]


def collapse(text: str) -> str:
    return " ".join(text.split())


def parse_line(
    text: str, options: ReaderOptions, period: StatementPeriod | None, choice: DateChoice
) -> ParsedLine | None:
    """The transaction on a line that starts with a date, or ``None`` when it cannot be read."""
    raw_dates, rest = scan_leading_dates(text, options.date_format)
    resolved = [resolve(raw, period) for raw in raw_dates]
    dates = [d for d in resolved if d is not None]
    if not dates or len(dates) != len(resolved):
        return None
    card = _CARD_DIGITS.match(rest)
    if card is not None and rest[card.end() :].strip():
        rest = rest[card.end() :].strip()

    tokens = find_money_tokens(rest, options.currency)
    if not tokens:
        return None
    description = rest[: tokens[0].start].strip()
    if not description:
        return None
    own = [token for token in tokens if not is_foreign(token, options.currency)]
    override = options.layout_override
    no_balance = override is not None and override.has_balance_column is False
    if not own or (no_balance and len(own) > 1):
        return None
    amount = own[0]

    earlier, later = min(dates), max(dates)
    alternate: date | None
    transaction_date, alternate = (
        (earlier, later) if choice is DateChoice.EARLIER else (later, earlier)
    )
    if len(dates) == 1:
        alternate = None
    return ParsedLine(
        transaction=ReadTransaction(
            date=transaction_date,
            alternate_date=alternate,
            description=description,
            amount_minor=amount.amount_minor,
            type=classify(description, is_credit=amount.is_credit),
        ),
        amount_count=len(own),
        two_dates=len(dates) == 2,
        notations=amount.notations,
    )
