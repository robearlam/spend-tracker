"""Vocabulary and regular expressions shared by the reader's small parsers."""

import re

from spend_tracker.domain.currencies import CURRENCIES

MONTHS: dict[str, int] = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

# Other common ISO codes, so a foreign amount in a currency the app does not offer is still foreign.
OTHER_CURRENCY_CODES = frozenset(
    {"AED", "ARS", "CLP", "COP", "EGP", "ISK", "KES", "MAD", "NGN", "PEN", "PKR", "QAR", "RON"}
    | {"RUB", "SAR", "UAH", "VND", "BGN", "HRK", "LKR", "BDT", "KWD", "OMR", "BHD", "JOD"}
)

KNOWN_CODES = frozenset(currency.code for currency in CURRENCIES) | OTHER_CURRENCY_CODES

# Words that make a line look like a column header row.
HEADER_VOCABULARY = frozenset(
    {
        "date",
        "processed",
        "posted",
        "transaction",
        "description",
        "details",
        "card",
        "reference",
        "amount",
        "debit",
        "credit",
        "balance",
    }
)

# Symbols that identify a currency in a money token, each mapped to the codes that use it. A
# single-letter symbol (ZAR's ``R``) is left out: it appears in ordinary descriptions.
SYMBOL_CODES: dict[str, frozenset[str]] = {}
for _currency in CURRENCIES:
    if len(_currency.symbol) > 1 and _currency.symbol in KNOWN_CODES:
        continue  # a code written as the symbol is handled as a code
    if len(_currency.symbol) == 1 and _currency.symbol.isalpha():
        continue
    SYMBOL_CODES[_currency.symbol] = SYMBOL_CODES.get(_currency.symbol, frozenset()) | {
        _currency.code
    }

_SYMBOLS_LONGEST_FIRST = sorted(SYMBOL_CODES, key=len, reverse=True)
SYMBOL_PATTERN = "|".join(re.escape(symbol) for symbol in _SYMBOLS_LONGEST_FIRST)
CODE_PATTERN = "|".join(sorted(KNOWN_CODES))

_MONTH_PATTERN = "|".join(sorted(MONTHS, key=len, reverse=True))
_YEAR = r"(?:19|20)\d{2}(?!\d)"

DATE_REGEX = re.compile(
    rf"""
    (?<![\w/.,])
    (?:
        (?P<iy>\d{{4}})(?P<isep>[/.-])(?P<im>\d{{1,2}})(?P=isep)(?P<id>\d{{1,2}})
      | (?P<na>\d{{1,2}})(?P<nsep>[/.-])(?P<nb>\d{{1,2}})(?P=nsep)(?P<ny>\d{{4}}|\d{{2}})
      | (?P<dd>\d{{1,2}})(?:st|nd|rd|th)?[ -]?(?P<dm>{_MONTH_PATTERN})\.?(?![A-Za-z])
            (?:,?[ ]+(?P<dy>{_YEAR}))?
      | (?P<mm>{_MONTH_PATTERN})\.?[ ]+(?P<md>\d{{1,2}})(?:st|nd|rd|th)?(?!\d)
            (?:,?[ ]+(?P<my>{_YEAR}))?
    )
    (?=\s|$|[-\u2013\u2014,;])
    """,
    re.VERBOSE | re.IGNORECASE,
)

_NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?"
_MINUS = "-\u2212\u2013"

MONEY_REGEX = re.compile(
    rf"""
    (?<![\w.,/])
    (?P<open>\()?
    (?P<sign1>[{_MINUS}])?
    (?:(?P<prefix>{SYMBOL_PATTERN}|{CODE_PATTERN})[ ]?)?
    (?P<sign2>[{_MINUS}])?
    (?P<number>{_NUMBER})
    (?:[ ]?(?P<suffix>{CODE_PATTERN})(?![A-Za-z])(?![ ]*[{_MINUS}(]?\d))?
    (?:[ ]?(?P<cr>CR|DR)(?![A-Za-z]))?
    (?P<sign3>[{_MINUS}])?
    (?P<close>\))?
    (?![\d/%]|[.,]\d)
    """,
    re.VERBOSE,
)
