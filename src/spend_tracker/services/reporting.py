"""The Reporting page: the spend of one timeframe, for one category or all of them, its change from
the timeframe before, its spread over time, its breakdown, its top merchants, the changes in
regular spending and its biggest purchases (ADR-014, ADR-016).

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
    regular_merchant_window,
)
from spend_tracker.domain.report_buckets import (
    BarUnit,
    Bucket,
    bar_labels,
    buckets,
    short_bar_labels,
)
from spend_tracker.domain.reports import (
    Mover,
    clamp_positive,
    divide_rounded,
    movers,
    percent_tenths,
    top_series,
    whole_percent,
)
from spend_tracker.domain.thresholds import (
    BIGGEST_PURCHASES_SHOWN,
    REGULAR_MERCHANT_MONTHS,
    REPORT_MOVERS_SHOWN,
    TOP_MERCHANTS,
    TRANSACTIONS_PAGE_SIZE,
)
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services.categories import CategoryChoice, category_choices
from spend_tracker.services.paging import Pagination, build_pagination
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
class BreakdownRow:
    name: str
    colour_index: int
    category_id: int | None  # set only for a category row (the link)
    spend_minor: int
    share_tenths: int | None  # None unless spend is positive
    change_minor: int | None  # None with no comparison


@dataclass(frozen=True, slots=True)
class Breakdown:
    rows: list[BreakdownRow]
    positive_count: int  # categories or merchants with positive spend

    @property
    def slices(self) -> list[BreakdownRow]:
        """The rows the doughnut can draw."""
        return [row for row in self.rows if row.spend_minor > 0]


@dataclass(frozen=True, slots=True)
class MerchantTotal:
    name: str
    spend_minor: int
    count: int  # purchases plus refunds
    bar_percent: int  # against the first merchant


@dataclass(frozen=True, slots=True)
class MerchantTransaction:
    date: dt.date
    description: str  # as printed
    amount_minor: int  # signed: negative for a refund
    is_refund: bool


@dataclass(frozen=True, slots=True)
class MerchantPanel:
    """One page of the transactions of the top merchant at ``rank``."""

    rank: int
    category_id: int | None  # the category the report is narrowed to
    rows: list[MerchantTransaction]
    pagination: Pagination


@dataclass(frozen=True, slots=True)
class Purchase:
    date: dt.date
    description: str  # as printed
    category_name: str
    colour_index: int
    amount_minor: int


@dataclass(frozen=True, slots=True)
class Movers:
    risen: list[Mover]
    fallen: list[Mover]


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
    breakdown: Breakdown | None  # None only with no transactions
    top_merchants: list[MerchantTotal]
    opened: MerchantPanel | None  # the top merchant whose transactions were asked for
    movers: Movers | None  # None with no comparison, or nothing spent in either timeframe
    biggest: list[Purchase]


def _series_values[K: (int, str)](
    rows: list[tuple[str, K, int]], ranked: list[K], bar_texts: list[str]
) -> tuple[list[tuple[K, list[int]]], list[int]]:
    """Each named (``ranked``) key's amount in every bar, and the amounts of all the other keys
    together. A key's negative spend in a bar counts as 0, before the others are summed."""
    index = {text: position for position, text in enumerate(bar_texts)}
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
    ranked: list[int] | list[str],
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
        named, others = _series_values(
            [(t, int(k), v) for t, k, v in rows], [int(key) for key in ranked], bar_texts
        )
        by_id = {category.id: category for category in categories}
        series = [
            ReportSeries(by_id[key].name, by_id[key].colour_index, values) for key, values in named
        ]
        other_label = OTHER_CATEGORIES_LABEL
    else:
        merchants, others = _series_values(
            [(t, str(k), v) for t, k, v in rows], [str(key) for key in ranked], bar_texts
        )
        series = [
            ReportSeries(name, rank, values)
            for rank, (name, values) in enumerate(merchants, start=1)
        ]
        other_label = OTHER_MERCHANTS_LABEL
    if any(others):
        series.append(ReportSeries(other_label, OTHER_SERIES_COLOUR, others))
    return OverTime(unit, bars, series)


def _breakdown(
    spends: dict[int | str, int],
    previous: dict[int | str, int] | None,
    ranked: list[int] | list[str],
    categories: list[CategoryChoice],
    category_id: int | None,
) -> Breakdown:
    """One row per category, or with a ``category_id`` one per ``ranked`` merchant and one for all
    the others. ``spends`` holds every key of the timeframe and ``previous`` every key of the one
    before (None with no comparison)."""
    # name, colour, category to link to, spend, spend before
    found: list[tuple[str, int, int | None, int, int]] = []
    before = previous or {}
    if category_id is None:
        found = [
            (c.name, c.colour_index, c.id, spends[c.id], before.get(c.id, 0))
            for c in categories
            if c.id in spends
        ]
        found.sort(key=lambda each: -each[3])  # by spend; stable, so ties keep the sort order
    else:
        named = [str(key) for key in ranked]
        found = [
            (name, rank, None, spends[name], before.get(name, 0))
            for rank, name in enumerate(named, start=1)
        ]
        rest = spends.keys() - set(named)
        if rest:
            # Everything the named rows do not hold, so that rows and changes add up to the total.
            rest_before = sum(before.values()) - sum(before.get(name, 0) for name in named)
            rest_spend = sum(spends[key] for key in rest)
            found.append(
                (OTHER_MERCHANTS_LABEL, OTHER_SERIES_COLOUR, None, rest_spend, rest_before)
            )
    positive_total = sum(spend for _, _, _, spend, _ in found if spend > 0)
    rows = [
        BreakdownRow(
            name=name,
            colour_index=colour,
            category_id=link,
            spend_minor=spend,
            share_tenths=percent_tenths(spend, positive_total) if spend > 0 else None,
            change_minor=None if previous is None else spend - spent_before,
        )
        for name, colour, link, spend, spent_before in found
    ]
    return Breakdown(rows, sum(1 for spend in spends.values() if spend > 0))


def _spend_by_key(
    session: Session, first: dt.date, after: dt.date, category_id: int | None
) -> dict[int | str, int]:
    rows = queries.spend_and_count_by_key(session, first, after, category_id)
    return {key: spend for key, spend, _ in rows}


@dataclass(frozen=True, slots=True)
class _Scope:
    """What a report covers: its category, its timeframe and the dates to query."""

    categories: list[CategoryChoice]
    category_id: int | None  # None is all categories, also for an unknown one
    first: dt.date  # of the data
    last: dt.date
    timeframe: TimeframeView
    start: dt.date  # the range listed is start <= date < after
    after: dt.date


def _scope(
    session: Session,
    categories: list[CategoryChoice],
    category_id: int | None,
    *,
    month: str | None,
    week: str | None,
    year: str | None,
    date_from: str | None,
    date_to: str | None,
    shown_from: str | None,
    shown_to: str | None,
) -> _Scope | None:
    """The scope of what the address asks; None with no transactions."""
    span = tx_queries.month_range(session)
    if span is None:
        return None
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
    chosen = category_id if any(c.id == category_id for c in categories) else None
    return _Scope(categories, chosen, first, last, timeframe, start, after)


def _top_merchants(session: Session, scope: _Scope) -> list[MerchantTotal]:
    rows = queries.top_merchants(
        session, scope.start, scope.after, TOP_MERCHANTS, scope.category_id
    )
    return [
        MerchantTotal(name, spend, count, divide_rounded(spend * 100, rows[0][1]))
        for name, spend, count in rows
    ]


def _panel(
    session: Session, scope: _Scope, top: list[MerchantTotal], rank: int | None, page: int
) -> MerchantPanel | None:
    """The page of transactions of the merchant at ``rank`` in ``top``; None when there is no such
    rank."""
    if rank is None or not 1 <= rank <= len(top):
        return None
    merchant = top[rank - 1]
    page_count = max(1, -(-merchant.count // TRANSACTIONS_PAGE_SIZE))
    pagination = build_pagination(page, page_count, merchant.count, TRANSACTIONS_PAGE_SIZE)
    rows = queries.merchant_transactions(
        session,
        scope.start,
        scope.after,
        scope.category_id,
        merchant.name,
        TRANSACTIONS_PAGE_SIZE,
        (pagination.page - 1) * TRANSACTIONS_PAGE_SIZE,
    )
    transactions = [
        MerchantTransaction(day, description, -amount if refund else amount, refund)
        for day, description, kind, amount in rows
        for refund in [kind == TransactionType.REFUND]
    ]
    return MerchantPanel(rank, scope.category_id, transactions, pagination)


def _movers(session: Session, scope: _Scope, before: Period, count: int) -> Movers | None:
    """The regular merchants whose spend changed; None when there is nothing to compare, judged
    on all merchants."""
    now = queries.spend_by_merchant(session, scope.start, scope.after, scope.category_id)
    earlier = queries.spend_by_merchant(session, before.start, before.end, scope.category_id)
    if count == 0 and not any(earlier.values()):
        return None
    first, last = regular_merchant_window(scope.after - dt.timedelta(days=1))
    regular = queries.regular_merchants(session, first, last, REGULAR_MERCHANT_MONTHS)
    risen, fallen = movers(
        {name: spend for name, spend in now.items() if name in regular},
        {name: spend for name, spend in earlier.items() if name in regular},
        REPORT_MOVERS_SHOWN,
    )
    return Movers(risen, fallen)


def _biggest(session: Session, scope: _Scope) -> list[Purchase]:
    by_id = {category.id: category for category in scope.categories}
    rows = queries.biggest_purchases(
        session, scope.start, scope.after, scope.category_id, BIGGEST_PURCHASES_SHOWN
    )
    return [
        Purchase(day, description, by_id[key].name, by_id[key].colour_index, amount)
        for day, description, key, amount in rows
    ]


def merchant_panel(
    session: Session,
    *,
    rank: int,
    page: int = 1,
    category_id: int | None = None,
    month: str | None = None,
    week: str | None = None,
    year: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    shown_from: str | None = None,
    shown_to: str | None = None,
) -> tuple[TimeframeView, MerchantPanel] | None:
    """One top merchant's transactions alone, for the report that the other arguments name. None
    when the list has no such rank."""
    scope = _scope(
        session,
        category_choices(session),
        category_id,
        month=month,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    if scope is None:
        return None
    panel = _panel(session, scope, _top_merchants(session, scope), rank, page)
    return None if panel is None else (scope.timeframe, panel)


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
    open_rank: int | None = None,
    page: int = 1,
) -> SpendReport:
    """The report for what the address asks. An unknown category means all categories.
    ``open_rank`` asks for a page of that top merchant's transactions too."""
    categories = category_choices(session)
    scope = _scope(
        session,
        categories,
        category_id,
        month=month,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    if scope is None:
        chosen = category_id if any(c.id == category_id for c in categories) else None
        return SpendReport(
            has_any_transactions=False,
            timeframe=None,
            categories=categories,
            category_id=chosen,
            total_minor=0,
            count=0,
            comparison=None,
            no_earlier_data=False,
            over_time=None,
            breakdown=None,
            top_merchants=[],
            opened=None,
            movers=None,
            biggest=[],
        )
    first, last, timeframe = scope.first, scope.last, scope.timeframe
    start, after, chosen = scope.start, scope.after, scope.category_id
    period = timeframe.period
    total, count = queries.spend_and_count(session, start, after, chosen)

    comparison: Comparison | None = None
    before = comparison_period(period) if period else None
    # "Earlier data" is any visible transaction, of any category.
    if before is not None and before.end > first:
        previous, _ = queries.spend_and_count(session, before.start, before.end, chosen)
        change = total - previous
        comparison = Comparison(before, previous, change, whole_percent(change, previous))

    spends = _spend_by_key(session, start, after, chosen)
    previous_spends = (
        _spend_by_key(session, comparison.period.start, comparison.period.end, chosen)
        if comparison
        else None
    )
    # Ranked once: the chart and the breakdown name the same keys in the same colours. One report's
    # keys are all category ids or all merchant names.
    ranked: list[int] | list[str] = (
        top_series({int(key): spend for key, spend in spends.items()})
        if chosen is None
        else top_series({str(key): spend for key, spend in spends.items()})
    )
    top = _top_merchants(session, scope)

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
            session, timeframe.kind, start, after, first, last, categories, chosen, ranked
        ),
        breakdown=_breakdown(spends, previous_spends, ranked, categories, chosen),
        top_merchants=top,
        opened=_panel(session, scope, top, open_rank, page),
        movers=_movers(session, scope, comparison.period, count) if comparison else None,
        biggest=_biggest(session, scope),
    )
