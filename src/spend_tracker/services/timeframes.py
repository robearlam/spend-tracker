"""The timeframe a page lists and where its picker leads, shared by every page that has the
picker (ADR-013, ADR-014)."""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import transactions as queries
from spend_tracker.domain.errors import DateRangeError
from spend_tracker.domain.months import clamp_month, month_bounds
from spend_tracker.domain.periods import (
    Period,
    PeriodKind,
    PeriodParams,
    clamp_period,
    custom_period,
    next_period,
    parse_day,
    parse_year,
    period_containing,
    period_label,
    period_params,
    previous_period,
    requested_kind,
)


@dataclass(frozen=True, slots=True)
class TimeframeView:
    """The timeframe listed and where its controls lead (as address parameters)."""

    kind: PeriodKind
    period: Period | None  # None for all time
    params: PeriodParams  # names the listed timeframe
    previous: PeriodParams | None  # None when that arrow is disabled or there are no arrows
    next: PeriodParams | None
    choices: tuple[tuple[PeriodKind, PeriodParams], ...]  # the picker's links, in its order
    from_value: str  # the range inputs: the days listed, or what was typed and refused
    to_value: str
    range_error: str | None

    def label(self, date_format: str) -> str:
        """``All time``, the week, month or year; empty for a custom range."""
        if self.period is None:
            return "All time"
        if self.kind is PeriodKind.CUSTOM:
            return ""
        return period_label(self.period, date_format)


def _choices(
    session: Session, period: Period | None, first: dt.date, last: dt.date
) -> tuple[tuple[PeriodKind, PeriodParams], ...]:
    """Where each picker link leads: the period holding the last day of the one shown, else (when
    that has no transaction) the one of the nearest earlier transaction, else of the first."""
    anchor = period.last if period is not None else last
    choices: list[tuple[PeriodKind, PeriodParams]] = []
    for kind in (PeriodKind.WEEK, PeriodKind.MONTH, PeriodKind.YEAR):
        target = period_containing(kind, anchor)
        found = queries.latest_date_before(session, target.end)
        choices.append((kind, period_params(period_containing(kind, found or first))))
    choices.append((PeriodKind.ALL, (("month", str(PeriodKind.ALL)),)))
    custom = Period(
        PeriodKind.CUSTOM,
        period.start if period is not None else first,
        period.end if period is not None else last + dt.timedelta(days=1),
    )
    choices.append((PeriodKind.CUSTOM, period_params(custom)))
    return tuple(choices)


def resolve_timeframe(
    session: Session,
    first: dt.date,
    last: dt.date,
    *,
    month: str | None,
    week: str | None,
    year: str | None,
    date_from: str | None,
    date_to: str | None,
    shown_from: str | None,
    shown_to: str | None,
) -> TimeframeView:
    """The timeframe to list for what the address asks, given data from ``first`` to ``last``."""
    kind = requested_kind(month, week, year, date_from, date_to)
    period: Period | None = None
    range_error: str | None = None

    if kind is PeriodKind.CUSTOM:
        start, end = parse_day(date_from), parse_day(date_to)
        period = custom_period(start, end)
        if period is None:
            if start is not None and end is not None:
                range_error = DateRangeError().message
            period = custom_period(parse_day(shown_from), parse_day(shown_to))
            if period is None:  # nothing to keep listing: the latest month, as the menu opens it
                kind, month, range_error = PeriodKind.MONTH, None, None

    if kind is PeriodKind.MONTH:
        period = Period(kind, *month_bounds(clamp_month(month, first, last)))
    elif kind in (PeriodKind.WEEK, PeriodKind.YEAR):
        if kind is PeriodKind.WEEK:
            asked = parse_day(week)
        else:
            number = parse_year(year)
            asked = dt.date(number, 1, 1) if number is not None else None
        period = clamp_period(period_containing(kind, asked or last), first, last)

    previous: PeriodParams | None = None
    following: PeriodParams | None = None
    if period is not None and kind is not PeriodKind.CUSTOM:
        if period.start > first:
            previous = period_params(previous_period(period))
        if period.end <= last:
            following = period_params(next_period(period))

    listed_first = period.start if period is not None else first
    listed_last = period.last if period is not None else last
    refused = range_error is not None
    return TimeframeView(
        kind=kind,
        period=period,
        params=period_params(period) if period is not None else (("month", str(kind)),),
        previous=previous,
        next=following,
        choices=_choices(session, period, first, last),
        from_value=(date_from or "") if refused else listed_first.isoformat(),
        to_value=(date_to or "") if refused else listed_last.isoformat(),
        range_error=range_error,
    )
