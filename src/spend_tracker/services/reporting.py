"""The Reporting page: the spend of one timeframe, for one category or all of them, its change from
the timeframe before and its spread over time (ADR-014).

Spend is purchases minus refunds; repayments and hidden rows never count. Reads only, so nothing
here commits.
"""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import reports as queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.domain.dates import format_date
from spend_tracker.domain.months import month_of
from spend_tracker.domain.periods import (
    Period,
    PeriodKind,
    PeriodParams,
    comparison_period,
    period_label,
)
from spend_tracker.domain.report_buckets import (
    BarUnit,
    Bucket,
    bar_labels,
    buckets,
    short_bar_labels,
)
from spend_tracker.domain.reports import clamp_positive, top_series, whole_percent
from spend_tracker.services.categories import CategoryChoice, category_choices
from spend_tracker.services.timeframes import TimeframeView, resolve_timeframe

OTHER_CATEGORIES_LABEL = "All other categories"
OTHER_MERCHANTS_LABEL = "All other merchants"
OTHER_SERIES_COLOUR = 13  # the grey of the palette

# How much of an ISO date names a bar of each unit.
_BUCKET_TEXT_LENGTH = {BarUnit.DAY: 10, BarUnit.MONTH: 7, BarUnit.YEAR: 4}


@dataclass(frozen=True, slots=True)
class Comparison:
    """A timeframe's spend against the one before it."""

    period: Period  # the earlier timeframe
    previous_minor: int
    change_minor: int  # total minus previous, signed
    percent: int | None  # signed whole percent; None unless previous is above 0

    def label(self, date_format: str) -> str:
        """The earlier timeframe as the picker names it; a custom one as its two days."""
        if self.period.kind is PeriodKind.CUSTOM:
            first = format_date(self.period.start, date_format)
            return f"{first} \u2013 {format_date(self.period.last, date_format)}"
        return period_label(self.period, date_format)


@dataclass(frozen=True, slots=True)
class ReportBar:
    label: str
    short_label: str  # for narrow screens
    link: PeriodParams | None  # the month or year the bar opens


@dataclass(frozen=True, slots=True)
class ReportSeries:
    label: str
    colour_index: int
    values_minor: list[int]  # one per bar, never negative


@dataclass(frozen=True, slots=True)
class OverTime:
    unit: BarUnit
    bars: list[ReportBar]
    series: list[ReportSeries]


@dataclass(frozen=True, slots=True)
class SpendReport:
    has_any_transactions: bool
    timeframe: TimeframeView | None  # None only with no transactions
    categories: list[CategoryChoice]
    category_id: int | None  # None is all categories
    total_minor: int
    count: int  # purchases plus refunds
    comparison: Comparison | None
    no_earlier_data: bool  # True only for a bounded timeframe with no comparison
    over_time: OverTime | None  # None only with no transactions


def rank_keys[K: (int, str)](rows: list[tuple[str, K, int]]) -> list[K]:
    """The keys to name, best first: ranked once by net spend over all the rows."""
    totals: dict[K, int] = {}
    for _, key, spend in rows:
        totals[key] = totals.get(key, 0) + spend
    return top_series(totals)


def _series_values[K: (int, str)](
    rows: list[tuple[str, K, int]], bar_texts: list[str]
) -> tuple[list[tuple[K, list[int]]], list[int]]:
    """Each named key's amount in every bar, and the amounts of all the other keys together. A
    key's negative spend in a bar counts as 0, before the others are summed."""
    index = {text: position for position, text in enumerate(bar_texts)}
    ranked = rank_keys(rows)
    named = {key: [0] * len(bar_texts) for key in ranked}
    others = [0] * len(bar_texts)
    for bar_text, key, spend in rows:
        values = named.get(key, others)
        values[index[bar_text]] += clamp_positive(spend)
    return [(key, named[key]) for key in ranked], others


def _bar_link(unit: BarUnit, bucket: Bucket, first: dt.date, last: dt.date) -> PeriodParams | None:
    """The month or year a bar opens. Days have none, nor do bars outside the data: the page would
    show another month instead."""
    if unit is BarUnit.DAY or bucket.start > last or bucket.end <= first:
        return None
    if unit is BarUnit.MONTH:
        return (("month", month_of(bucket.start)),)
    return (("year", f"{bucket.start.year:04d}"),)


def _over_time(
    session: Session,
    kind: PeriodKind,
    start: dt.date,
    after: dt.date,
    first: dt.date,
    last: dt.date,
    categories: list[CategoryChoice],
    category_id: int | None,
) -> OverTime:
    unit, spans = buckets(kind, start, after, first, last)
    bars = [
        ReportBar(label, short_label, _bar_link(unit, bucket, first, last))
        for bucket, label, short_label in zip(
            spans,
            bar_labels(kind, unit, spans),
            short_bar_labels(kind, unit, spans),
            strict=True,
        )
    ]
    bar_texts = [bucket.start.isoformat()[: _BUCKET_TEXT_LENGTH[unit]] for bucket in spans]
    rows = queries.spend_by_bucket_and_key(session, start, after, unit, category_id)
    if category_id is None:
        named, others = _series_values([(t, int(k), v) for t, k, v in rows], bar_texts)
        by_id = {category.id: category for category in categories}
        series = [
            ReportSeries(by_id[key].name, by_id[key].colour_index, values) for key, values in named
        ]
        other_label = OTHER_CATEGORIES_LABEL
    else:
        merchants, others = _series_values([(t, str(k), v) for t, k, v in rows], bar_texts)
        series = [
            ReportSeries(name, rank, values)
            for rank, (name, values) in enumerate(merchants, start=1)
        ]
        other_label = OTHER_MERCHANTS_LABEL
    if any(others):
        series.append(ReportSeries(other_label, OTHER_SERIES_COLOUR, others))
    return OverTime(unit, bars, series)


def spending_report(
    session: Session,
    *,
    category_id: int | None = None,
    month: str | None = None,
    week: str | None = None,
    year: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    shown_from: str | None = None,
    shown_to: str | None = None,
) -> SpendReport:
    """The report for what the address asks. An unknown category means all categories."""
    categories = category_choices(session)
    chosen = category_id if any(c.id == category_id for c in categories) else None
    span = tx_queries.month_range(session)
    if span is None:
        return SpendReport(False, None, categories, chosen, 0, 0, None, False, None)
    first, last = span
    timeframe = resolve_timeframe(
        session,
        first,
        last,
        month=month,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    period = timeframe.period
    start, after = (period.start, period.end) if period else (first, last + dt.timedelta(days=1))
    total, count = queries.spend_and_count(session, start, after, chosen)

    comparison: Comparison | None = None
    before = comparison_period(period) if period else None
    # "Earlier data" is any visible transaction, of any category.
    if before is not None and before.end > first:
        previous, _ = queries.spend_and_count(session, before.start, before.end, chosen)
        change = total - previous
        comparison = Comparison(before, previous, change, whole_percent(change, previous))

    return SpendReport(
        has_any_transactions=True,
        timeframe=timeframe,
        categories=categories,
        category_id=chosen,
        total_minor=total,
        count=count,
        comparison=comparison,
        no_earlier_data=period is not None and comparison is None,
        over_time=_over_time(
            session, timeframe.kind, start, after, first, last, categories, chosen
        ),
    )
