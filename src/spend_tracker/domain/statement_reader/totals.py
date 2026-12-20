"""The totals a statement prints about itself (purchases and credits), when it prints them."""

import re
from collections.abc import Iterable

from spend_tracker.domain.statement_reader.amounts import own_currency_tokens
from spend_tracker.domain.statement_reader.models import StatementTotals
from spend_tracker.domain.statement_reader.period import starts_with_date

_TOTAL_PURCHASES = re.compile(r"\btotal\s+(?:purchases|debits)\b", re.IGNORECASE)
_PURCHASES = re.compile(r"\b(?:purchases|debits)\b", re.IGNORECASE)
_TOTAL_CREDITS = re.compile(r"\btotal\s+(?:credits|refunds)\b", re.IGNORECASE)
_CREDITS = re.compile(r"\bcredits\b", re.IGNORECASE)


def _first_amount(
    lines: list[str], patterns: tuple[re.Pattern[str], ...], currency: str
) -> int | None:
    for pattern in patterns:
        for line in lines:
            if not pattern.search(line):
                continue
            tokens = own_currency_tokens(line, currency)
            if tokens:
                return tokens[-1].amount_minor
    return None


def find_totals(lines: Iterable[str], date_format: str, currency: str) -> StatementTotals:
    plain = [line for line in lines if not starts_with_date(line, date_format)]
    return StatementTotals(
        purchases_minor=_first_amount(plain, (_TOTAL_PURCHASES, _PURCHASES), currency),
        credits_minor=_first_amount(plain, (_TOTAL_CREDITS, _CREDITS), currency),
    )
