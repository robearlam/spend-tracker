"""The Insights page: ranked recommendations for one month.

Rules that need no history (fees and interest, and the subscriptions rules, which fire only on real
charges) always run; rules that compare with earlier months
run only when the selected month has at least ``INSIGHTS_MIN_MONTHS`` calendar months of data up to
and including it. Building a report only reads; dismissing and restoring an entry each commit
once. Logs hold counts, never descriptions.
"""

import datetime as dt
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import dismissals
from spend_tracker.db.repositories import insights as queries
from spend_tracker.db.repositories import reports as report_queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.db.repositories.insights import FeeRow, SpendRow
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.errors import RecommendationNotFoundError
from spend_tracker.domain.insights import (
    FeeCharge,
    InsightKind,
    MerchantIncrease,
    MonthPurchase,
    MonthSeries,
    Recommendation,
    biggest_risers,
    category_creep,
    covered_merchants,
    creep_recommendation,
    enough_history,
    fees_recommendation,
    frequent_small_purchases,
    history_note,
    merchant_increases,
    price_rise_recommendation,
    rank,
    riser_recommendation,
    small_purchases_recommendation,
    subscriptions_recommendations,
    total_saving,
)
from spend_tracker.domain.months import clamp_month, month_bounds, month_of, shift_month
from spend_tracker.domain.recurring import (
    Charge,
    PriceRise,
    Subscription,
    find_price_rise,
    find_subscription,
)
from spend_tracker.domain.reports import average_window
from spend_tracker.domain.thresholds import (
    CREEP_PREVIOUS_MONTHS,
    DASHBOARD_RECOMMENDATIONS_SHOWN,
    FEE_KEYWORDS,
    FEES_WINDOW_MONTHS,
    PRICE_RISE_WINDOW_MONTHS,
    SUBSCRIPTION_WINDOW_MONTHS,
)
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import budgets
from spend_tracker.services.budgets import BudgetLine, BudgetSuggestion
from spend_tracker.services.transactions import MonthPicker

logger = logging.getLogger(__name__)

_FEES_CATEGORY_KEY = next(
    category.name.lower() for category in DEFAULT_CATEGORIES if category.key == "fees_interest"
)


@dataclass(frozen=True, slots=True)
class LinkedTransaction:
    """A transaction behind a recommendation; ``month`` is its own month, for the link."""

    id: int
    date: dt.date
    description: str
    amount_minor: int
    month: str


@dataclass(frozen=True, slots=True)
class MonthSpend:
    month: str  # YYYY-MM
    spend_minor: int


@dataclass(frozen=True, slots=True)
class CategoryIncrease:
    """What is behind a category increase: the category's recent months and its merchants."""

    category_id: int
    months: tuple[MonthSpend, ...]  # previous months oldest first, then the selected one
    merchants: tuple[MerchantIncrease, ...]


@dataclass(frozen=True, slots=True)
class InsightItem:
    recommendation: Recommendation
    transactions: list[LinkedTransaction]
    increase: CategoryIncrease | None = None  # only for a category increase


@dataclass(frozen=True, slots=True)
class AboveUsual:
    """A category above its 12-month average, shown in the "Above your usual" card."""

    category_id: int
    name: str
    colour_index: int
    title: str
    detail: str
    amounts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class SubscriptionLine:
    """A recurring payment, as a row of the "Recurring payments" card."""

    merchant: str
    category_name: str
    colour_index: int
    last_date: dt.date
    monthly_minor: int
    annual_minor: int
    is_new: bool
    rise_percent: int | None  # the whole-percent price rise inside the last 12 months, if any


@dataclass(frozen=True, slots=True)
class PriceRiseLine:
    """A price rise, as a row of the "Price rises" card."""

    merchant: str
    month: str  # the month of the higher charge
    before_minor: int
    now_minor: int
    percent: int
    extra_per_year_minor: int


@dataclass(frozen=True, slots=True)
class InsightsReport:
    has_any_transactions: bool
    month: str | None
    picker: MonthPicker | None
    items: list[InsightItem]  # ranked, biggest saving first
    total_saving_minor: int
    months_of_data: int
    enough_history: bool
    history_note: str  # shown when ``enough_history`` is False
    above_usual: list[AboveUsual]  # the creep categories, for the "Above your usual" card
    subscriptions: list[SubscriptionLine]  # biggest monthly cost first
    subscriptions_monthly_minor: int
    subscriptions_annual_minor: int
    price_rises: list[PriceRiseLine]  # newest first
    budgets: list[BudgetLine]  # every budgeted category against this month, whatever the history
    suggestions: list[BudgetSuggestion] | None  # None unless "Suggest budgets" was pressed

    @property
    def has_saving(self) -> bool:
        """Whether any listed recommendation has a saving, so a total is worth showing."""
        return any(item.recommendation.saving_minor is not None for item in self.items)


def _empty_report() -> InsightsReport:
    return InsightsReport(
        has_any_transactions=False,
        month=None,
        picker=None,
        items=[],
        total_saving_minor=0,
        months_of_data=0,
        enough_history=False,
        history_note=history_note(),
        above_usual=[],
        subscriptions=[],
        subscriptions_monthly_minor=0,
        subscriptions_annual_minor=0,
        price_rises=[],
        budgets=[],
        suggestions=None,
    )


def _fees_category_id(session: Session) -> int | None:
    """The Fees & Interest category's id, or None when it was deleted. A renamed one is not found
    by name, which is fine: the keywords still catch the charges."""
    return session.scalar(select(Category.id).where(Category.name_key == _FEES_CATEGORY_KEY))


def _fees_item(session: Session, selected: str) -> InsightItem | None:
    first, _ = month_bounds(shift_month(selected, 1 - FEES_WINDOW_MONTHS))
    month_first, after = month_bounds(selected)
    rows = queries.fee_candidates(session, first, after, FEE_KEYWORDS, _fees_category_id(session))
    window_total = sum(
        row.amount_minor if row.type == TransactionType.PURCHASE else -row.amount_minor
        for row in rows
    )
    in_month = [
        row
        for row in rows
        if row.type == TransactionType.PURCHASE and month_first <= row.date < after
    ]
    charges = [FeeCharge(row.id, row.date, row.description, row.amount_minor) for row in in_month]
    recommendation = fees_recommendation(charges, window_total)
    if recommendation is None:
        return None
    return InsightItem(recommendation, [_linked(row) for row in in_month])


def _linked(row: FeeRow) -> LinkedTransaction:
    return LinkedTransaction(
        row.id, row.date, row.description, row.amount_minor, month_of(row.date)
    )


def _linked_spend(row: SpendRow) -> LinkedTransaction:
    """A refund is linked with a negative amount, so it shows with a minus sign."""
    amount = row.amount_minor if row.type == TransactionType.PURCHASE else -row.amount_minor
    return LinkedTransaction(row.id, row.date, row.description, amount, month_of(row.date))


def _category_increase(
    category_id: int,
    selected: str,
    window: Sequence[str],
    rows: Sequence[SpendRow],
    category_totals: Mapping[tuple[str, int], int],
    merchant_totals: Mapping[tuple[str, int, str], int],
) -> CategoryIncrease:
    """``rows`` are the selected month's rows in the category; ``window`` starts no earlier than
    the data, so no month before it is shown."""
    months = tuple(
        MonthSpend(month, category_totals.get((month, category_id), 0))
        for month in (*window[-CREEP_PREVIOUS_MONTHS:], selected)
    )
    series = [
        MonthSeries(
            key=merchant,
            name=merchant,
            month_minor=merchant_totals.get((selected, category_id, merchant), 0),
            history_minor=tuple(merchant_totals.get((m, category_id, merchant), 0) for m in window),
        )
        for merchant in sorted({row.merchant for row in rows})
    ]
    return CategoryIncrease(category_id, months, tuple(merchant_increases(series)))


def _history_items(
    session: Session, selected: str, first_month: str
) -> tuple[list[InsightItem], list[AboveUsual]]:
    """Category creep, frequent small purchases and biggest risers for ``selected``."""
    window = average_window(selected, first_month)
    month_first, after = month_bounds(selected)
    first, _ = month_bounds(window[0] if window else selected)

    category_totals: dict[tuple[str, int], int] = {
        (month, category_id): spend
        for month, category_id, spend, _count in report_queries.spend_by_month_and_category(
            session, first, after
        )
    }
    merchant_totals: dict[tuple[str, str], int] = {
        (month, merchant): spend
        for month, merchant, spend in queries.merchant_spend_by_month(session, first, after)
    }
    month_rows = queries.month_spending(session, month_first, after)
    categories = {
        int(row[0]): (str(row[1]), int(row[2]))
        for row in session.execute(select(Category.id, Category.name, Category.colour_index))
    }
    # "Other" is the catch-all for unmatched payments, so it is not a spending habit to compare.
    other_ids = set(session.scalars(select(Category.id).where(Category.is_other.is_(True))))

    category_ids = {row.category_id for row in month_rows}
    category_series = [
        MonthSeries(
            key=str(category_id),
            name=categories[category_id][0],
            month_minor=category_totals.get((selected, category_id), 0),
            history_minor=tuple(category_totals.get((m, category_id), 0) for m in window),
        )
        for category_id in sorted(category_ids)
        if category_id not in other_ids and category_totals.get((selected, category_id), 0) > 0
    ]
    merchants = sorted({row.merchant for row in month_rows})
    merchant_series = [
        MonthSeries(
            key=merchant,
            name=merchant,
            month_minor=merchant_totals.get((selected, merchant), 0),
            history_minor=tuple(merchant_totals.get((m, merchant), 0) for m in window),
        )
        for merchant in merchants
    ]

    items: list[InsightItem] = []
    above_usual: list[AboveUsual] = []

    creeping = category_creep(category_series)
    by_category_merchant: dict[tuple[str, int, str], int] = {}
    if creeping:
        by_category_merchant = {
            (month, category_id, merchant): spend
            for month, category_id, merchant, spend in queries.category_merchant_spend_by_month(
                session, first, after, [int(found.key) for found in creeping]
            )
        }
    for found in creeping:
        rows = [row for row in month_rows if str(row.category_id) == found.key]
        recommendation = creep_recommendation(found, [row.id for row in rows])
        increase = _category_increase(
            int(found.key), selected, window, rows, category_totals, by_category_merchant
        )
        items.append(InsightItem(recommendation, [_linked_spend(row) for row in rows], increase))
        name, colour_index = categories[int(found.key)]
        above_usual.append(
            AboveUsual(
                category_id=int(found.key),
                name=name,
                colour_index=colour_index,
                title=recommendation.title,
                detail=recommendation.detail,
                amounts=recommendation.amounts,
            )
        )

    purchases = [
        MonthPurchase(row.id, row.merchant, row.amount_minor)
        for row in month_rows
        if row.type == TransactionType.PURCHASE
    ]
    small = frequent_small_purchases(purchases)
    by_id = {row.id: row for row in month_rows}
    for each in small:
        recommendation = small_purchases_recommendation(each)
        items.append(
            InsightItem(recommendation, [_linked_spend(by_id[i]) for i in each.transaction_ids])
        )

    creep_ids = {int(found.key) for found in creeping}
    skip = {row.merchant for row in month_rows if row.category_id in creep_ids}
    skip |= {each.merchant for each in small}
    for found in biggest_risers(merchant_series, skip):
        rows = [row for row in month_rows if row.merchant == found.key]
        recommendation = riser_recommendation(found, [row.id for row in rows])
        items.append(InsightItem(recommendation, [_linked_spend(row) for row in rows]))

    logger.debug(
        "History rules: %d creep, %d small purchases, %d items",
        len(creeping),
        len(small),
        len(items),
    )
    return items, above_usual


def _linked_charge(charge: Charge) -> LinkedTransaction:
    return LinkedTransaction(
        charge.id, charge.date, charge.description, charge.amount_minor, month_of(charge.date)
    )


def _subscription_items(
    session: Session, selected: str, dismissed: Mapping[tuple[str, str], int]
) -> tuple[list[InsightItem], list[SubscriptionLine], list[PriceRiseLine]]:
    """The subscriptions audit, call-outs, new notes and price rises for ``selected``, with the
    rows of the two cards. They run whatever the history, since they only fire on real charges.

    A dismissed subscription (same monthly cost as when dismissed) is dropped before anything is
    built, so the audit, call-outs, rows and totals all leave it out; a dismissed price rise
    (same extra per year) is dropped the same way."""
    selected_first, after = month_bounds(selected)
    first, _ = month_bounds(
        shift_month(selected, -(PRICE_RISE_WINDOW_MONTHS - 1 + 2 * SUBSCRIPTION_WINDOW_MONTHS))
    )
    rows = queries.recurring_candidate_charges(session, first, after, selected_first)
    first_dates = queries.first_purchase_dates(session, selected_first, after)

    by_merchant: dict[str, list[Charge]] = {}
    for row in rows:
        by_merchant.setdefault(row.merchant, []).append(
            Charge(row.id, row.date, row.description, row.amount_minor, row.category_id)
        )
    charge_by_id = {charge.id: charge for each in by_merchant.values() for charge in each}

    subscriptions: list[Subscription] = []
    rises: list[PriceRise] = []
    for merchant in sorted(by_merchant):
        charges = by_merchant[merchant]
        sub = find_subscription(merchant, charges, selected, first_dates[merchant])
        if sub is not None and dismissed.get(("subscriptions", merchant)) != sub.monthly_minor:
            subscriptions.append(sub)
        rise = find_price_rise(merchant, charges, selected)
        if rise is not None and dismissed.get(("price_rise", merchant)) != rise.increase_minor * 12:
            rises.append(rise)

    categories = {
        int(row[0]): (str(row[1]), int(row[2]))
        for row in session.execute(select(Category.id, Category.name, Category.colour_index))
    }
    other_ids = set(session.scalars(select(Category.id).where(Category.is_other.is_(True))))

    category_names = {key: value[0] for key, value in categories.items()}
    recommendations = subscriptions_recommendations(subscriptions, category_names, other_ids)
    # A call-out or a new note already counts the merchant's full (risen) annual cost, so its
    # price-rise entry would count the rise twice. The Price rises card still lists it.
    covered = covered_merchants(subscriptions, category_names, other_ids)
    recommendations += [
        price_rise_recommendation(rise) for rise in rises if rise.merchant not in covered
    ]
    items = [
        InsightItem(
            recommendation,
            [
                _linked_charge(charge_by_id[charge_id])
                for charge_id in recommendation.transaction_ids
            ],
        )
        for recommendation in recommendations
    ]

    rise_percent = {rise.merchant: rise.percent for rise in rises}
    lines = [
        SubscriptionLine(
            merchant=sub.merchant,
            category_name=categories[sub.category_id][0],
            colour_index=categories[sub.category_id][1],
            last_date=sub.last_date,
            monthly_minor=sub.monthly_minor,
            annual_minor=sub.annual_minor,
            is_new=sub.is_new,
            rise_percent=rise_percent.get(sub.merchant),
        )
        for sub in sorted(subscriptions, key=lambda each: (-each.monthly_minor, each.merchant))
    ]
    rise_lines = [
        PriceRiseLine(
            merchant=rise.merchant,
            month=rise.month,
            before_minor=rise.before_minor,
            now_minor=rise.now_minor,
            percent=rise.percent,
            extra_per_year_minor=rise.increase_minor * 12,
        )
        for rise in sorted(rises, key=lambda each: (each.month, each.merchant), reverse=True)
    ]
    logger.debug(
        "Subscription rules: %d recurring, %d price rises, %d items",
        len(subscriptions),
        len(rises),
        len(items),
    )
    return items, lines, rise_lines


def _budget_lines(session: Session, selected: str) -> list[BudgetLine]:
    """The budgeted categories against ``selected``'s spend: the dashboard's own figures, through
    the same function, so both pages list the same over-budget categories."""
    month_first, after = month_bounds(selected)
    spend = {
        category_id: amount
        for _month, category_id, amount, _count in report_queries.spend_by_month_and_category(
            session, month_first, after
        )
    }
    return budgets.budget_lines(session, spend)


@dataclass(frozen=True, slots=True)
class _Ranked:
    """The rule results for one month, dismissals already applied."""

    selected: str
    picker: MonthPicker
    months_of_data: int
    ready: bool
    items: list[InsightItem]
    above_usual: list[AboveUsual]
    subscriptions: list[SubscriptionLine]
    price_rises: list[PriceRiseLine]


def _ranked_items(
    session: Session, month: str | None, dismissed: Mapping[tuple[str, str], int]
) -> _Ranked | None:
    """Every rule run for ``month`` and the ranked result, leaving out what ``dismissed`` hides.
    None when the account has no transactions."""
    span = tx_queries.month_range(session)
    if span is None:
        return None
    first_day, last_day = span
    first_month, last_month = month_of(first_day), month_of(last_day)
    selected = clamp_month(month, first_day, last_day)
    picker = MonthPicker(
        month=selected,
        previous=shift_month(selected, -1) if selected > first_month else None,
        next=shift_month(selected, 1) if selected < last_month else None,
    )

    _, after = month_bounds(selected)
    months_of_data = queries.months_with_data_until(session, after)
    ready = enough_history(months_of_data)

    items: list[InsightItem] = []
    fees = _fees_item(session, selected)
    if fees is not None:
        items.append(fees)
    above_usual: list[AboveUsual] = []
    if ready:
        history_items, above_usual = _history_items(session, selected, first_month)
        items.extend(history_items)
    subscription_items, subscription_lines, price_rise_lines = _subscription_items(
        session, selected, dismissed
    )
    items.extend(subscription_items)

    # A subscription's dismissal was applied before its recommendations were built (its stored
    # amount is the monthly cost); every other kind is judged by the saving it shows.
    items = [item for item in items if not _is_dismissed(item.recommendation, dismissed)]
    by_key = {(item.recommendation.kind, item.recommendation.key): item for item in items}
    ranked = [by_key[(each.kind, each.key)] for each in rank(item.recommendation for item in items)]
    creeping = {
        item.recommendation.key for item in ranked if item.recommendation.kind == InsightKind.CREEP
    }
    above_usual = [each for each in above_usual if str(each.category_id) in creeping]
    logger.debug("Insights built: %d recommendations", len(ranked))
    return _Ranked(
        selected=selected,
        picker=picker,
        months_of_data=months_of_data,
        ready=ready,
        items=ranked,
        above_usual=above_usual,
        subscriptions=subscription_lines,
        price_rises=price_rise_lines,
    )


def _is_dismissed(recommendation: Recommendation, dismissed: Mapping[tuple[str, str], int]) -> bool:
    if recommendation.kind == InsightKind.SUBSCRIPTIONS:
        return False
    stored = dismissed.get((str(recommendation.kind), recommendation.key))
    return stored is not None and stored == recommendation.saving_minor


def insights_for_month(
    session: Session, month: str | None, *, suggest: bool = False
) -> InsightsReport:
    """The recommendations for ``month`` (the latest month with data by default).

    An unknown, malformed or out-of-range month falls back to the latest. With ``suggest`` the
    report also holds the proposed budgets for that month; nothing is saved. Entries the user
    dismissed stay out while their amount is unchanged.
    """
    return _build(session, month, suggest=suggest, dismissed=dismissals.all_dismissals(session))


def _build(
    session: Session,
    month: str | None,
    *,
    suggest: bool,
    dismissed: Mapping[tuple[str, str], int],
) -> InsightsReport:
    found = _ranked_items(session, month, dismissed)
    if found is None:
        return _empty_report()
    return InsightsReport(
        has_any_transactions=True,
        month=found.selected,
        picker=found.picker,
        items=found.items,
        total_saving_minor=total_saving(item.recommendation for item in found.items),
        months_of_data=found.months_of_data,
        enough_history=found.ready,
        history_note=history_note(),
        above_usual=found.above_usual,
        subscriptions=found.subscriptions,
        subscriptions_monthly_minor=sum(line.monthly_minor for line in found.subscriptions),
        subscriptions_annual_minor=sum(line.annual_minor for line in found.subscriptions),
        price_rises=found.price_rises,
        budgets=_budget_lines(session, found.selected),
        suggestions=budgets.suggest_budgets(session, found.selected) if suggest else None,
    )


def top_recommendations(
    session: Session, month: str | None, limit: int = DASHBOARD_RECOMMENDATIONS_SHOWN
) -> list[InsightItem]:
    """The ``limit`` biggest-saving recommendations for ``month`` that the user has not dismissed,
    for the dashboard. Budgets and suggestions are not computed. An empty account gives ``[]``."""
    found = _ranked_items(session, month, dismissals.all_dismissals(session))
    if found is None:
        return []
    with_saving = [item for item in found.items if item.recommendation.saving_minor is not None]
    return with_saving[:limit]


@dataclass(frozen=True, slots=True)
class DismissedEntry:
    """What was dismissed, for the toast: a name to show and the amount it was dismissed at."""

    kind: str
    key: str
    name: str
    amount_minor: int


def _kind_of(kind: str) -> InsightKind:
    try:
        parsed = InsightKind(kind)
    except ValueError:
        raise RecommendationNotFoundError from None
    if parsed == InsightKind.BUDGETS:
        raise RecommendationNotFoundError
    return parsed


def dismiss(session: Session, kind: str, key: str, month: str | None) -> DismissedEntry:
    """Mark the entry "Not relevant" at its current amount, replacing an earlier dismissal.

    The amount is read from a fresh report for ``month`` that ignores dismissals (never posted by
    the browser). Raises ``RecommendationNotFoundError`` when no such entry exists.
    """
    parsed = _kind_of(kind)
    # A dismissed subscription decides whether its price rise is listed (see
    # ``_subscription_items``), so the others are judged with those dismissals applied.
    hidden: dict[tuple[str, str], int] = {}
    if parsed != InsightKind.SUBSCRIPTIONS:
        hidden = {
            pair: amount
            for pair, amount in dismissals.all_dismissals(session).items()
            if pair[0] == str(InsightKind.SUBSCRIPTIONS)
        }
    found = _ranked_items(session, month, hidden)
    if found is None:
        raise RecommendationNotFoundError
    name: str
    amount: int
    if parsed == InsightKind.SUBSCRIPTIONS:
        line = next((each for each in found.subscriptions if each.merchant == key), None)
        if line is None:
            raise RecommendationNotFoundError
        name, amount = line.merchant, line.monthly_minor
    else:
        item = next(
            (
                each
                for each in found.items
                if each.recommendation.kind == parsed
                and each.recommendation.key == key
                and each.recommendation.saving_minor is not None
            ),
            None,
        )
        if item is None or item.recommendation.saving_minor is None:
            raise RecommendationNotFoundError
        name, amount = _entry_name(session, item.recommendation), item.recommendation.saving_minor
    dismissals.upsert(session, str(parsed), key, amount)
    session.commit()
    logger.info("Recommendation dismissed: kind=%s", parsed)
    return DismissedEntry(str(parsed), key, name, amount)


def _entry_name(session: Session, recommendation: Recommendation) -> str:
    """What to call a dismissed recommendation in the toast: a merchant, a category or "Fees"."""
    if recommendation.kind == InsightKind.CREEP:
        name = session.scalar(select(Category.name).where(Category.id == int(recommendation.key)))
        return name or "Category"
    if recommendation.kind == InsightKind.FEES:
        return "Fees and interest"
    return recommendation.key


def undismiss(session: Session, kind: str, key: str) -> None:
    """Bring the entry back. Raises ``RecommendationNotFoundError`` for an unknown kind; a
    dismissal that is already gone is not an error."""
    parsed = _kind_of(kind)
    dismissals.delete_one(session, str(parsed), key)
    session.commit()
    logger.info("Recommendation restored: kind=%s", parsed)
