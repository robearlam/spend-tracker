"""The monthly dashboard: one month's spend, how it compares, and where it went.

Spend is purchases minus refunds, grouped by the effective transaction date; repayments never
count. Reads only, so nothing here commits.
"""

import logging
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import reports as queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.months import (
    clamp_month,
    month_bounds,
    month_of,
    months_between,
    shift_month,
)
from spend_tracker.domain.reports import (
    average_window,
    clamp_positive,
    divide_rounded,
    percent_tenths,
    top_series,
)
from spend_tracker.domain.thresholds import (
    DASHBOARD_TRANSACTIONS_SHOWN,
    SPEND_OVER_TIME_MONTHS,
    TOP_MERCHANTS,
)
from spend_tracker.services import budgets
from spend_tracker.services.budgets import BudgetLine
from spend_tracker.services.transactions import CategoryOption, MonthPicker, TransactionRow

logger = logging.getLogger(__name__)

OTHER_SERIES_LABEL = "All other categories"
OTHER_SERIES_COLOUR = 13  # the grey of the palette


@dataclass(frozen=True, slots=True)
class Change:
    """A month's spend against a baseline. ``percent_tenths`` is None when a percentage means
    nothing: the baseline is not positive, or nothing changed."""

    amount_minor: int
    baseline_minor: int
    percent_tenths: int | None


@dataclass(frozen=True, slots=True)
class CategorySpend:
    id: int
    name: str
    colour_index: int
    spend_minor: int  # negative when refunds beat purchases
    share_tenths: int | None  # None unless this spend is positive
    budget: BudgetLine | None = None  # the category's budget against this month, if it has one


@dataclass(frozen=True, slots=True)
class MerchantSpend:
    name: str
    spend_minor: int
    count: int  # purchases plus refunds
    bar_percent: int  # of the first merchant's spend


@dataclass(frozen=True, slots=True)
class SpendSeries:
    label: str
    colour_index: int
    values_minor: list[int]  # one per month, never negative


@dataclass(frozen=True, slots=True)
class SpendOverTime:
    months: list[str]  # YYYY-MM, oldest first, the last is the selected month
    selected_index: int
    series: list[SpendSeries]

    @property
    def has_spending(self) -> bool:
        return any(value for series in self.series for value in series.values_minor)


@dataclass(frozen=True, slots=True)
class DashboardTransactions:
    """The transactions card: the month's first rows after the card's own search and category."""

    rows: list[TransactionRow]
    total_count: int  # every row that matches, repayments included
    search: str
    category_id: int | None
    categories: list[CategoryOption]

    @property
    def shown(self) -> int:
        return len(self.rows)

    @property
    def filtered(self) -> bool:
        return bool(self.search) or self.category_id is not None


@dataclass(frozen=True, slots=True)
class MonthlyDashboard:
    has_any_transactions: bool
    month: str | None
    picker: MonthPicker | None
    total_minor: int
    purchase_refund_count: int
    transaction_count: int  # every transaction of the month
    repayment_count: int
    previous_month: str | None
    versus_previous: Change | None  # None: no earlier months
    versus_average: Change | None  # None: no earlier months
    average_minor: int
    categories: list[CategorySpend]
    top_merchants: list[MerchantSpend]
    over_time: SpendOverTime
    transactions: DashboardTransactions
    budgets: list[BudgetLine]  # every budgeted category, with or without spend this month

    @property
    def has_spending(self) -> bool:
        return self.purchase_refund_count > 0

    @property
    def over_budget(self) -> list[BudgetLine]:
        """The budgeted categories whose spend is above their budget, in category order."""
        return [line for line in self.budgets if line.is_over]

    @property
    def on_track_count(self) -> int:
        return len(self.budgets) - len(self.over_budget)

    @property
    def chart_categories(self) -> list[CategorySpend]:
        """The categories the doughnut draws: the ones with a positive spend."""
        return [category for category in self.categories if category.spend_minor > 0]


@dataclass(frozen=True, slots=True)
class _Cell:
    spend: int = 0
    count: int = 0


@dataclass(slots=True)
class _Totals:
    by_month: dict[str, int] = field(default_factory=dict)
    cells: dict[tuple[str, int], _Cell] = field(default_factory=dict)

    def add(self, month: str, category_id: int, spend: int, count: int) -> None:
        self.by_month[month] = self.by_month.get(month, 0) + spend
        self.cells[(month, category_id)] = _Cell(spend, count)

    def total(self, month: str) -> int:
        return self.by_month.get(month, 0)


def _change(total: int, baseline: int) -> Change:
    amount = total - baseline
    tenths = percent_tenths(amount, baseline) if amount != 0 else None
    return Change(
        amount_minor=amount,
        baseline_minor=baseline,
        # A change that rounds to 0.0% shows no chip; the amount is still shown.
        percent_tenths=tenths if tenths != 0 else None,
    )


def _empty_dashboard(
    categories: list[CategoryOption], search: str, category_id: int | None
) -> MonthlyDashboard:
    return MonthlyDashboard(
        has_any_transactions=False,
        month=None,
        picker=None,
        total_minor=0,
        purchase_refund_count=0,
        transaction_count=0,
        repayment_count=0,
        previous_month=None,
        versus_previous=None,
        versus_average=None,
        average_minor=0,
        categories=[],
        top_merchants=[],
        over_time=SpendOverTime(months=[], selected_index=0, series=[]),
        transactions=DashboardTransactions([], 0, search, category_id, categories),
        budgets=[],
    )


def _over_time(month: str, totals: _Totals, names: dict[int, Category]) -> SpendOverTime:
    months = months_between(shift_month(month, 1 - SPEND_OVER_TIME_MONTHS), month)
    values: dict[int, list[int]] = {}
    for index, each in enumerate(months):
        for category_id in names:
            cell = totals.cells.get((each, category_id))
            if cell is not None:
                values.setdefault(category_id, [0] * len(months))[index] = clamp_positive(
                    cell.spend
                )
    ranked = top_series({category_id: sum(series) for category_id, series in values.items()})
    series = [
        SpendSeries(names[category_id].name, names[category_id].colour_index, values[category_id])
        for category_id in ranked
    ]
    others = [0] * len(months)
    for category_id, category_values in values.items():
        if category_id not in ranked:
            others = [left + right for left, right in zip(others, category_values, strict=True)]
    series.append(SpendSeries(OTHER_SERIES_LABEL, OTHER_SERIES_COLOUR, others))
    return SpendOverTime(months=months, selected_index=len(months) - 1, series=series)


def monthly_dashboard(
    session: Session, *, month: str | None, search: str, category_id: int | None
) -> MonthlyDashboard:
    """Everything the dashboard shows for the asked month (the latest month with data by default).

    An unknown, malformed or out-of-range month falls back to the latest; an unknown category is
    ignored. ``search`` and ``category_id`` narrow the transactions card only.
    """
    categories = list(session.scalars(select(Category).order_by(Category.sort_order, Category.id)))
    by_id = {category.id: category for category in categories}
    options = [CategoryOption(category.id, category.name) for category in categories]
    resolved_category = category_id if category_id in by_id else None
    term = search.strip()

    span = tx_queries.month_range(session)
    if span is None:
        return _empty_dashboard(options, term, resolved_category)

    first_day, last_day = span
    first_month, last_month = month_of(first_day), month_of(last_day)
    selected = clamp_month(month, first_day, last_day)
    picker = MonthPicker(
        month=selected,
        previous=shift_month(selected, -1) if selected > first_month else None,
        next=shift_month(selected, 1) if selected < last_month else None,
    )

    month_first, month_after = month_bounds(selected)
    window_first, _ = month_bounds(shift_month(selected, -SPEND_OVER_TIME_MONTHS))
    totals = _Totals()
    for row_month, row_category, spend, count in queries.spend_by_month_and_category(
        session, window_first, month_after
    ):
        totals.add(row_month, row_category, spend, count)

    total = totals.total(selected)
    in_month = [
        (category, totals.cells[(selected, category.id)])
        for category in categories
        if (selected, category.id) in totals.cells
    ]
    ranked = sorted(in_month, key=lambda pair: (-pair[1].spend, pair[0].sort_order, pair[0].id))
    budget_lines = budgets.budget_lines(
        session, {category.id: cell.spend for category, cell in in_month}
    )
    line_by_category = {line.category_id: line for line in budget_lines}
    # A share is of the positive spends, as the doughnut draws them, so the rows sum to 100%.
    positive_total = sum(cell.spend for _, cell in in_month if cell.spend > 0)
    category_rows = [
        CategorySpend(
            id=category.id,
            name=category.name,
            colour_index=category.colour_index,
            spend_minor=cell.spend,
            share_tenths=percent_tenths(cell.spend, positive_total) if cell.spend > 0 else None,
            budget=line_by_category.get(category.id),
        )
        for category, cell in ranked
    ]

    previous = shift_month(selected, -1)
    versus_previous = _change(total, totals.total(previous)) if previous >= first_month else None
    window = average_window(selected, first_month)
    average = (
        divide_rounded(sum(totals.total(each) for each in window), len(window)) if window else 0
    )
    versus_average = _change(total, average) if window else None

    merchants = queries.top_merchants(session, month_first, month_after, TOP_MERCHANTS)
    leading = merchants[0][1] if merchants else 1
    top = [
        MerchantSpend(name, spend, count, divide_rounded(spend * 100, leading))
        for name, spend, count in merchants
    ]

    transaction_count, repayment_count = queries.month_counts(session, month_first, month_after)
    filters = TransactionFilters(
        date_range=(month_first, month_after), search=term, category_id=resolved_category
    )
    matching, _ = tx_queries.count_and_spend(session, filters)
    records = tx_queries.list_page(session, filters, DASHBOARD_TRANSACTIONS_SHOWN, 0)
    rows = [
        TransactionRow(
            id=record.id,
            date=record.date,
            description=record.description,
            merchant=record.merchant,
            amount_minor=record.amount_minor,
            type=record.type,
            category_name=record.category_name,
            colour_index=record.colour_index,
            note=record.note,
            edited=record.edited,
        )
        for record in records
    ]

    logger.debug("Dashboard built: %d categories", len(category_rows))
    return MonthlyDashboard(
        has_any_transactions=True,
        month=selected,
        picker=picker,
        total_minor=total,
        purchase_refund_count=sum(cell.count for _, cell in in_month),
        transaction_count=transaction_count,
        repayment_count=repayment_count,
        previous_month=previous,
        versus_previous=versus_previous,
        versus_average=versus_average,
        average_minor=average,
        categories=category_rows,
        top_merchants=top,
        over_time=_over_time(selected, totals, by_id),
        transactions=DashboardTransactions(rows, matching, term, resolved_category, options),
        budgets=budget_lines,
    )
