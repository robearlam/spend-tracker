"""Jinja filters that show money, dates and months the way the account asked for.

Templates never format these by hand: ``{{ amount_minor | money(currency) }}``,
``{{ day | date(date_format) }}`` and ``{{ "2026-11" | month_label }}``.
"""

import datetime as dt
import string
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace

from spend_tracker.domain.budgets import amount_text
from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.dates import format_date
from spend_tracker.domain.money import format_money

_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


_DAY_NAMES = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def day_heading(day: dt.date) -> str:
    """``2026-11-28`` as ``Saturday 28 November`` (English names, whatever the locale)."""
    return f"{_DAY_NAMES[day.weekday()]} {day.day} {_MONTH_NAMES[day.month - 1]}"


def currency_symbol(currency_code: str) -> str:
    """``AUD`` as ``$``: the prefix of an amount field."""
    return get_currency(currency_code).symbol


def amount_field(amount_minor: int) -> str:
    """An amount as it is typed into a field (``600``, ``600.50``): no symbol, no commas."""
    return amount_text(amount_minor)


def money(amount_minor: int, currency_code: str) -> str:
    """``5500`` in AUD is ``$55.00``; the amount is hundredths, whatever the currency."""
    return format_money(amount_minor, get_currency(currency_code))


def compact_money(amount_minor: int, currency_code: str) -> str:
    """Whole amounts without cents (``$1,080``), others with them (``$371.76``).

    A zero-decimal currency always shows whole units, as ``money`` does.
    """
    currency = get_currency(currency_code)
    if amount_minor % 100 == 0 and currency.decimals != 0:
        return format_money(amount_minor, replace(currency, decimals=0))
    return format_money(amount_minor, currency)


class _InsightFormatter(string.Formatter):
    """Fills ``{name}`` and ``{name:compact}`` from plain names only: no attributes, no indexes."""

    def __init__(self, currency_code: str) -> None:
        super().__init__()
        self._currency_code = currency_code

    def get_field(
        self, field_name: str, args: Sequence[object], kwargs: Mapping[str, object]
    ) -> tuple[object, str]:
        return self.get_value(field_name, args, kwargs), field_name

    def format_field(self, value: object, format_spec: str) -> str:
        if not isinstance(value, int):
            raise TypeError("insight amounts are integers")
        if format_spec == "compact":
            return compact_money(value, self._currency_code)
        if format_spec:
            raise ValueError("unknown insight format")
        return money(value, self._currency_code)


def insight_text(
    text: str, amounts: Mapping[str, int] | Iterable[tuple[str, int]], currency_code: str
) -> str:
    """A recommendation's text with its amounts filled in: ``{x}`` as ``money``, ``{x:compact}``
    as ``compact_money``. Text that cannot be filled (an unknown name, stray braces) is returned
    as it is rather than failing the page."""
    try:
        return _InsightFormatter(currency_code).vformat(text, (), dict(amounts))
    except (KeyError, IndexError, ValueError, TypeError):
        return text


def percent(tenths: int) -> str:
    """``247`` tenths of a percent as ``24.7%``; a negative one gets the real minus sign."""
    sign = "\u2212" if tenths < 0 else ""
    whole, fraction = divmod(abs(tenths), 10)
    return f"{sign}{whole}.{fraction}%"


def date(day: dt.date, date_format: str) -> str:
    """A date in the account's date format (``03/04/2026``, ``04/03/2026`` or ``2026-03-04``)."""
    return format_date(day, date_format)


def time_utc(moment: dt.datetime) -> str:
    """The time of day of a stored (timezone-aware) moment, in UTC: ``09:00 UTC``."""
    return f"{moment.astimezone(dt.UTC):%H:%M} UTC"


def month_label(year_month: str) -> str:
    """``2026-11`` as ``November 2026``."""
    year, _, month = year_month.partition("-")
    return f"{_MONTH_NAMES[int(month) - 1]} {int(year)}"
