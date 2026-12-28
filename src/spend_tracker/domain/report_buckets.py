"""The bars of the Reporting page's chart: their unit, their days and their labels (ADR-014).

Pure functions. Month names are English whatever the locale, and so are the weekday names.
"""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum

from spend_tracker.domain.months import month_of, short_month_name
from spend_tracker.domain.periods import PeriodKind
from spend_tracker.domain.thresholds import REPORT_DAY_BARS_MAX_DAYS, REPORT_MONTH_BARS_MAX_MONTHS

_WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class BarUnit(StrEnum):
    DAY = "day"
    MONTH = "month"
    YEAR = "year"


@dataclass(frozen=True, slots=True)
class Bucket:
    """The days of one bar: ``start`` is the first, ``end`` the day after the last."""

    start: dt.date
    end: dt.date


def _months_touched(start: dt.date, end: dt.date) -> int:
    """How many calendar months the days from ``start`` up to (not including) ``end`` touch."""
    last = end - dt.timedelta(days=1)
    return (last.year * 12 + last.month) - (start.year * 12 + start.month) + 1


def bar_unit(kind: PeriodKind, start: dt.date, end: dt.date) -> BarUnit:
    """The unit of the bars for the days listed: ``start`` up to (not including) ``end``."""
    if kind in (PeriodKind.WEEK, PeriodKind.MONTH):
        return BarUnit.DAY
    if kind is PeriodKind.YEAR:
        return BarUnit.MONTH
    if kind is PeriodKind.CUSTOM and (end - start).days <= REPORT_DAY_BARS_MAX_DAYS:
        return BarUnit.DAY
    return (
        BarUnit.MONTH
        if _months_touched(start, end) <= REPORT_MONTH_BARS_MAX_MONTHS
        else BarUnit.YEAR
    )


def _following(unit: BarUnit, day: dt.date) -> dt.date:
    """The first day of the calendar day, month or year after the one holding ``day``."""
    if unit is BarUnit.DAY:
        return day + dt.timedelta(days=1)
    if unit is BarUnit.MONTH:
        return dt.date(day.year + day.month // 12, day.month % 12 + 1, 1)
    return dt.date(day.year + 1, 1, 1)


def buckets(
    kind: PeriodKind, start: dt.date, end: dt.date, first: dt.date, last: dt.date
) -> tuple[BarUnit, list[Bucket]]:
    """The unit and the bars of the days from ``start`` up to (not including) ``end``, each cut to
    those days. ``first`` and ``last`` are the days of the first and last data: the yearly bars of
    a custom range that lie wholly outside them are dropped from both ends."""
    unit = bar_unit(kind, start, end)
    found: list[Bucket] = []
    current = start
    while current < end:
        following = min(_following(unit, current), end)
        found.append(Bucket(current, following))
        current = following
    if kind is PeriodKind.CUSTOM and unit is BarUnit.YEAR:
        # Only the ends can lie outside the data, which is one unbroken run of days.
        found = [bucket for bucket in found if bucket.end > first and bucket.start <= last]
    return unit, found


def _weekday(day: dt.date) -> str:
    return _WEEKDAY_NAMES[day.weekday()]


def bar_labels(kind: PeriodKind, unit: BarUnit, bars: list[Bucket]) -> list[str]:
    """Each bar's label (design standard section 8)."""
    if unit is BarUnit.YEAR:
        return [str(bar.start.year) for bar in bars]
    if unit is BarUnit.MONTH:
        names = [short_month_name(month_of(bar.start)) for bar in bars]
        if len({bar.start.year for bar in bars}) <= 1:
            return names
        return [f"{name} {bar.start.year}" for name, bar in zip(names, bars, strict=True)]
    if kind is PeriodKind.MONTH:
        return [str(bar.start.day) for bar in bars]
    if kind is PeriodKind.WEEK:
        return [f"{_weekday(bar.start)} {bar.start.day}" for bar in bars]
    return [f"{bar.start.day} {short_month_name(month_of(bar.start))}" for bar in bars]


def short_bar_labels(kind: PeriodKind, unit: BarUnit, bars: list[Bucket]) -> list[str]:
    """Each bar's label on a narrow screen."""
    if unit is BarUnit.YEAR:
        return [f"'{bar.start.year % 100:02d}" for bar in bars]
    if unit is BarUnit.MONTH:
        return [short_month_name(month_of(bar.start))[0] for bar in bars]
    if kind is PeriodKind.WEEK:
        return [f"{_weekday(bar.start)[0]} {bar.start.day}" for bar in bars]
    return [str(bar.start.day) for bar in bars]
