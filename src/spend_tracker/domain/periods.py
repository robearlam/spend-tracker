"""The timeframes of the Transactions page: week, month, year, all time and custom (ADR-013).

Pure functions. A week runs Monday to Sunday.
"""

import calendar
import datetime as dt
from dataclasses import dataclass
from enum import StrEnum

from spend_tracker.domain.dates import format_date
from spend_tracker.domain.months import MONTH_NAMES, month_bounds, month_of
from spend_tracker.domain.thresholds import REGULAR_MERCHANT_WINDOW_MONTHS

# The last year a typed day or year may name, so that the day after a period always exists.
_LAST_YEAR = 9998

PeriodParams = tuple[tuple[str, str], ...]  # the address parameters that name a timeframe


class PeriodKind(StrEnum):
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"
    ALL = "all"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class Period:
    """A run of days: ``start`` is the first, ``end`` the day after the last."""

    kind: PeriodKind
    start: dt.date
    end: dt.date

    @property
    def last(self) -> dt.date:
        return self.end - dt.timedelta(days=1)


def _digits(text: str) -> bool:
    return text.isascii() and text.isdigit()


def parse_day(text: str | None) -> dt.date | None:
    """``text`` as a date if it is exactly ``YYYY-MM-DD`` and a real one, else None."""
    if text is None or len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    year, month, day = text[:4], text[5:7], text[8:]
    if not (_digits(year) and _digits(month) and _digits(day)) or int(year) > _LAST_YEAR:
        return None
    try:
        return dt.date(int(year), int(month), int(day))
    except ValueError:
        return None


def parse_year(text: str | None) -> int | None:
    """``text`` as a year if it is exactly four digits naming 1 to 9998, else None."""
    if text is None or len(text) != 4 or not _digits(text):
        return None
    year = int(text)
    return year if 1 <= year <= _LAST_YEAR else None


def requested_kind(
    month: str | None,
    week: str | None,
    year: str | None,
    date_from: str | None,
    date_to: str | None,
) -> PeriodKind:
    """Which kind of timeframe an address asks for: a range, else a week, a year or a month."""
    if date_from is not None or date_to is not None:
        return PeriodKind.CUSTOM
    if week is not None:
        return PeriodKind.WEEK
    if year is not None:
        return PeriodKind.YEAR
    return PeriodKind.ALL if month == PeriodKind.ALL else PeriodKind.MONTH


def period_containing(kind: PeriodKind, day: dt.date) -> Period:
    """The week, month or year that holds ``day``."""
    if kind is PeriodKind.WEEK:
        monday = day - dt.timedelta(days=day.weekday())
        return Period(kind, monday, monday + dt.timedelta(days=7))
    if kind is PeriodKind.MONTH:
        return Period(kind, *month_bounds(month_of(day)))
    if kind is PeriodKind.YEAR:
        return Period(kind, dt.date(day.year, 1, 1), dt.date(day.year + 1, 1, 1))
    raise ValueError(f"A {kind} timeframe is not found from one day")


def custom_period(first: dt.date | None, last: dt.date | None) -> Period | None:
    """The range from ``first`` to ``last``, both included; None if one is missing or they are
    the wrong way round."""
    if first is None or last is None or last < first:
        return None
    return Period(PeriodKind.CUSTOM, first, last + dt.timedelta(days=1))


def previous_period(period: Period) -> Period:
    return period_containing(period.kind, period.start - dt.timedelta(days=1))


def comparison_period(period: Period) -> Period | None:
    """What ``period`` is compared with (ADR-014): the week, month or year before, or the same
    number of days before a custom range. None for all time, or when it would be before year 1."""
    if period.kind is PeriodKind.ALL:
        return None
    if period.kind is PeriodKind.CUSTOM:
        length = period.end - period.start
        if period.start - dt.date.min < length:
            return None
        return Period(period.kind, period.start - length, period.start)
    if period.start == dt.date.min:
        return None
    return previous_period(period)


def regular_merchant_window(last_day: dt.date) -> tuple[dt.date, dt.date]:
    """The first and last day, both included, of the REGULAR_MERCHANT_WINDOW_MONTHS whole
    calendar months ending with the month of ``last_day``; never before ``date.min``."""
    year, month = last_day.year, last_day.month
    last = dt.date(year, month, calendar.monthrange(year, month)[1])
    # Months counted from year 0, so index 12 is January of year 1.
    index = year * 12 + month - 1 - (REGULAR_MERCHANT_WINDOW_MONTHS - 1)
    if index < 12:
        return dt.date.min, last
    return dt.date(index // 12, index % 12 + 1, 1), last


def next_period(period: Period) -> Period:
    return period_containing(period.kind, period.end)


def clamp_period(period: Period, first: dt.date, last: dt.date) -> Period:
    """A week, month or year wholly outside the data becomes the nearest one with data."""
    if period.end <= first:
        return period_containing(period.kind, first)
    if period.start > last:
        return period_containing(period.kind, last)
    return period


def period_params(period: Period) -> PeriodParams:
    if period.kind is PeriodKind.WEEK:
        return (("week", period.start.isoformat()),)
    if period.kind is PeriodKind.MONTH:
        return (("month", month_of(period.start)),)
    if period.kind is PeriodKind.YEAR:
        return (("year", f"{period.start.year:04d}"),)
    if period.kind is PeriodKind.CUSTOM:
        return (("from", period.start.isoformat()), ("to", period.last.isoformat()))
    return (("month", str(PeriodKind.ALL)),)


def period_label(period: Period, date_format: str) -> str:
    """The name of a week, month or year, the week's days in the account's date format."""
    if period.kind is PeriodKind.WEEK:
        first = format_date(period.start, date_format)
        return f"{first} \u2013 {format_date(period.last, date_format)}"
    if period.kind is PeriodKind.MONTH:
        return f"{MONTH_NAMES[period.start.month - 1]} {period.start.year}"
    if period.kind is PeriodKind.YEAR:
        return str(period.start.year)
    raise ValueError(f"A {period.kind} timeframe has no label of its own")
