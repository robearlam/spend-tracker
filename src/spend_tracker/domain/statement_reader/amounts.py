"""Money tokens: finding amounts in a line, spotting foreign ones, reading credit notations."""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.statement_reader.models import CreditNotation
from spend_tracker.domain.statement_reader.tokens import MONEY_REGEX, SYMBOL_CODES
from spend_tracker.domain.thresholds import MAX_TRAILING_WHOLE_AMOUNTS


@dataclass(frozen=True, slots=True)
class MoneyToken:
    start: int
    end: int
    amount_minor: int  # a positive magnitude, in hundredths of the printed unit
    symbol: str | None
    code: str | None
    has_decimals: bool
    notations: tuple[CreditNotation, ...]

    @property
    def is_credit(self) -> bool:
        return bool(self.notations)


def to_minor(number_text: str) -> int:
    """``1,234.5`` becomes 123450: hundredths of the printed unit, rounded half up."""
    value = Decimal(number_text.replace(",", ""))
    return int((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def find_money_tokens(text: str, currency_code: str) -> list[MoneyToken]:
    """Every amount in ``text``, in order, foreign ones included.

    A number without decimals counts only for a zero-decimal currency, and only in the run of
    amounts at the end of the line, so store numbers in descriptions are never amounts.
    """
    zero_decimal = get_currency(currency_code).decimals == 0
    found: list[MoneyToken] = []
    for match in MONEY_REGEX.finditer(text):
        number = match.group("number")
        has_decimals = "." in number
        notations: list[CreditNotation] = []
        if match.group("cr") == "CR":
            notations.append(CreditNotation.CR)
        if match.group("sign1") or match.group("sign2"):
            notations.append(CreditNotation.LEADING_MINUS)
        if match.group("sign3"):
            notations.append(CreditNotation.TRAILING_MINUS)
        if match.group("open") and match.group("close"):
            notations.append(CreditNotation.PARENTHESES)
        prefix = match.group("prefix")
        suffix = match.group("suffix")
        symbol = prefix if prefix in SYMBOL_CODES else None
        code = suffix or (prefix if prefix not in SYMBOL_CODES else None)
        found.append(
            MoneyToken(
                start=match.start(),
                end=match.end(),
                amount_minor=to_minor(number),
                symbol=symbol,
                code=code,
                has_decimals=has_decimals,
                notations=tuple(notations),
            )
        )
    return _drop_loose_whole_numbers(text, found, currency_code, zero_decimal=zero_decimal)


def _drop_loose_whole_numbers(
    text: str, tokens: list[MoneyToken], currency_code: str, *, zero_decimal: bool
) -> list[MoneyToken]:
    if all(token.has_decimals for token in tokens):
        return tokens
    run: list[int] = []
    next_start = len(text)
    for index in range(len(tokens) - 1, -1, -1):
        token = tokens[index]
        if text[token.end : next_start].strip():
            break
        run.append(index)
        next_start = token.start
    run.reverse()
    # A store code is printed with a leading zero, and only an amount and a balance follow the
    # description, so a longer run is an amount, a balance and then a code.
    candidates = [
        index
        for index in run
        if not tokens[index].has_decimals and not _has_leading_zero(text, tokens[index])
    ]
    trailing = set(candidates[:MAX_TRAILING_WHOLE_AMOUNTS])
    # A whole number printed with a foreign symbol or code is clearly an amount: keep it so it is
    # dropped as foreign and stays out of the description.
    return [
        token
        for index, token in enumerate(tokens)
        if token.has_decimals
        or (zero_decimal and index in trailing)
        or is_foreign(token, currency_code)
    ]


def _has_leading_zero(text: str, token: MoneyToken) -> bool:
    """A whole number such as ``0042``: a store or terminal code, never an amount."""
    if token.has_decimals:
        return False
    digits = re.search(r"\d[\d,]*", text[token.start : token.end])
    return digits is not None and len(digits.group()) > 1 and digits.group().startswith("0")


def is_foreign(token: MoneyToken, currency_code: str) -> bool:
    """True when the token is printed in a currency other than the user's."""
    if token.code is not None:
        return token.code != currency_code
    if token.symbol is None or token.symbol == "$":
        return False
    return currency_code not in SYMBOL_CODES[token.symbol]


def own_currency_tokens(text: str, currency_code: str) -> list[MoneyToken]:
    return [t for t in find_money_tokens(text, currency_code) if not is_foreign(t, currency_code)]
