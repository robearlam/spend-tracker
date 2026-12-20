"""Jinja filters that show money, dates and months the way the account asked for.

Templates never format these by hand: ``{{ amount_minor | money(currency) }}``,
``{{ day | date(date_format) }}`` and ``{{ "2026-11" | month_label }}``.
"""

import datetime as dt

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


def money(amount_minor: int, currency_code: str) -> str:
    """``5500`` in AUD is ``$55.00``; the amount is hundredths, whatever the currency."""
    return format_money(amount_minor, get_currency(currency_code))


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
