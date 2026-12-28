"""The Reporting page: the spend of one timeframe, for one category or all of them, and its change
from the timeframe before (ADR-014).

Spend is purchases minus refunds; repayments and hidden rows never count. Reads only, so nothing
here commits.
"""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import reports as queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.domain.dates import format_date
from spend_tracker.domain.periods import Period, PeriodKind, comparison_period, period_label
from spend_tracker.domain.reports import whole_percent
from spend_tracker.services.categories import CategoryChoice, category_choices
from spend_tracker.services.timeframes import TimeframeView, resolve_timeframe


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
class SpendReport:
    has_any_transactions: bool
    timeframe: TimeframeView | None  # None only with no transactions
    categories: list[CategoryChoice]
    category_id: int | None  # None is all categories
    total_minor: int
    count: int  # purchases plus refunds
    comparison: Comparison | None
    no_earlier_data: bool  # True only for a bounded timeframe with no comparison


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
        return SpendReport(False, None, categories, chosen, 0, 0, None, False)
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
    )
