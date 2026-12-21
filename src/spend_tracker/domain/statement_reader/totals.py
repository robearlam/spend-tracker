"""The totals a statement prints about itself (purchases and credits), when it prints them."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from spend_tracker.domain.statement_reader.amounts import own_currency_tokens
from spend_tracker.domain.statement_reader.models import StatementTotals
from spend_tracker.domain.statement_reader.period import starts_with_date

_TOTAL_PURCHASES = re.compile(r"\btotal\s+(?:purchases|debits)\b", re.IGNORECASE)
_PURCHASES = re.compile(r"\b(?:purchases|debits)\b", re.IGNORECASE)
_TOTAL_CREDITS = re.compile(r"\btotal\s+(?:credits|refunds)\b", re.IGNORECASE)
_CREDITS = re.compile(r"\bcredits\b", re.IGNORECASE)


def _total_amount(lines: list[str], pattern: re.Pattern[str], currency: str) -> int | None:
    """The last own-currency amount of the first ``Total ...`` line that has one."""
    for line in lines:
        if not pattern.search(line):
            continue
        tokens = own_currency_tokens(line, currency)
        if tokens:
            return tokens[-1].amount_minor
    return None


def _labelled_amount(
    lines: list[str], label: re.Pattern[str], other: re.Pattern[str], currency: str
) -> int | None:
    """The first own-currency amount after a bare label, on a line holding only that label.

    A footer such as ``Purchases and credits  $10.00  $20.00`` names both and says which amount
    is which only by position, so it gives no total.
    """
    for line in lines:
        matches = list(label.finditer(line))
        if len(matches) != 1 or other.search(line):
            continue
        after = matches[0].end()
        for token in own_currency_tokens(line, currency):
            if token.start >= after:
                return token.amount_minor
    return None


def _first_amount(
    lines: list[str],
    total: re.Pattern[str],
    label: re.Pattern[str],
    other: re.Pattern[str],
    currency: str,
) -> int | None:
    found = _total_amount(lines, total, currency)
    if found is not None:
        return found
    return _labelled_amount(lines, label, other, currency)


@dataclass(frozen=True, slots=True)
class TotalsMismatch:
    """A total the statement prints that the extracted rows do not add up to."""

    kind: str  # "purchases" or "credits"
    extracted_minor: int
    statement_minor: int


def check_totals(
    totals: StatementTotals, purchases_minor: int, credits_minor: int
) -> list[TotalsMismatch]:
    """The totals that exist on the statement and differ from the extracted sums."""
    mismatches: list[TotalsMismatch] = []
    if totals.purchases_minor is not None and totals.purchases_minor != purchases_minor:
        mismatches.append(TotalsMismatch("purchases", purchases_minor, totals.purchases_minor))
    if totals.credits_minor is not None and totals.credits_minor != credits_minor:
        mismatches.append(TotalsMismatch("credits", credits_minor, totals.credits_minor))
    return mismatches


def find_totals(lines: Iterable[str], date_format: str, currency: str) -> StatementTotals:
    plain = [line for line in lines if not starts_with_date(line, date_format)]
    return StatementTotals(
        purchases_minor=_first_amount(plain, _TOTAL_PURCHASES, _PURCHASES, _CREDITS, currency),
        credits_minor=_first_amount(plain, _TOTAL_CREDITS, _CREDITS, _PURCHASES, currency),
    )
