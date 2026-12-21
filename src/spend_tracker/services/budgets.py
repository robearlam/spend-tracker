"""Budgets: set, change and clear a category's monthly budget, see how a month stands against them,
and suggest starting amounts.

Reads return frozen dataclasses. Each change is one unit of work: it checks everything first, then
writes, then commits once. Logs hold ids and counts, never amounts.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import budgets as store
from spend_tracker.db.repositories import reports as report_queries
from spend_tracker.domain.budgets import BudgetStatus, parse_budget_minor, suggest_budget_minor
from spend_tracker.domain.errors import (
    BudgetAmountError,
    CategoryNotFoundError,
    InvalidBudgetsError,
)
from spend_tracker.domain.months import month_bounds, months_between, shift_month
from spend_tracker.domain.thresholds import BUDGET_SUGGEST_AVERAGE_MONTHS

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BudgetLine:
    """One budgeted category's month: what it spent against what it may."""

    category_id: int
    name: str
    colour_index: int
    budget_minor: int
    spend_minor: int
    over_minor: int
    left_minor: int
    percent: int  # 0 to 100, for the bar
    is_over: bool


@dataclass(frozen=True, slots=True)
class BudgetSuggestion:
    """A proposed monthly budget for a category, and the budget it has now (if any)."""

    category_id: int
    name: str
    colour_index: int
    suggested_minor: int
    current_minor: int | None


def budget_lines(session: Session, spend_by_category: Mapping[int, int]) -> list[BudgetLine]:
    """Every budgeted category in category order, against its spend (none counts as 0).

    The dashboard and Insights both call this with the month's spend, so they list the same
    over-budget categories. One query.
    """
    lines: list[BudgetLine] = []
    for record in store.all_budgets(session):
        status = BudgetStatus(record.amount_minor, spend_by_category.get(record.category_id, 0))
        lines.append(
            BudgetLine(
                category_id=record.category_id,
                name=record.name,
                colour_index=record.colour_index,
                budget_minor=status.budget_minor,
                spend_minor=status.spend_minor,
                over_minor=status.over_minor,
                left_minor=status.left_minor,
                percent=status.percent,
                is_over=status.is_over,
            )
        )
    return lines


def budget_amounts(session: Session) -> dict[int, int]:
    """Category id to its budget in hundredths, for the categories that have one."""
    return store.amounts_by_category(session)


def set_budget(session: Session, category_id: int, amount_text: str) -> int | None:
    """Set, change or (with a blank amount) clear a category's budget; returns the saved amount.

    ``CategoryNotFoundError`` for an unknown category and ``BudgetAmountError`` for an amount that
    is not positive, has more than two decimals or is too large: nothing changes then. One commit.
    """
    if session.get(Category, category_id) is None:
        raise CategoryNotFoundError
    if not amount_text.strip():
        store.delete_for_category(session, category_id)
        session.commit()
        logger.info("Budget cleared: category %d", category_id)
        return None
    amount = parse_budget_minor(amount_text)
    store.upsert(session, category_id, amount)
    session.commit()
    logger.info("Budget saved: category %d", category_id)
    return amount


def save_budgets(session: Session, entries: Sequence[tuple[int, str]]) -> int:
    """Save the typed budgets of several categories at once; returns how many were saved.

    A blank amount is skipped (it never clears a budget). Every other amount is checked first: if
    any is wrong, ``InvalidBudgetsError`` carries each bad category's message and nothing is
    saved. One commit.
    """
    errors: dict[int, str] = {}
    known = set(session.scalars(select(Category.id)))
    chosen: list[tuple[int, int]] = []
    for category_id, text in entries:
        if not text.strip():
            continue
        if category_id not in known:
            errors[category_id] = CategoryNotFoundError().message
            continue
        try:
            chosen.append((category_id, parse_budget_minor(text)))
        except BudgetAmountError as error:
            errors[category_id] = error.message
    if errors:
        raise InvalidBudgetsError(errors)
    for category_id, amount in chosen:
        store.upsert(session, category_id, amount)
    session.commit()
    logger.info("Budgets saved: %d", len(chosen))
    return len(chosen)


def suggest_budgets(session: Session, month: str) -> list[BudgetSuggestion]:
    """A proposed budget for each category with spending in the 3 calendar months ending with
    ``month``, in category order. Nothing is saved.

    The proposal is 10% below the average of those months, rounded to $10; the average always
    divides by 3, so a category with one month of data gets a third of it. Categories whose total
    is zero or negative, or whose proposal would be $0, are left out. Reads only.
    """
    window = months_between(shift_month(month, 1 - BUDGET_SUGGEST_AVERAGE_MONTHS), month)
    first, _ = month_bounds(window[0])
    _, after = month_bounds(month)
    totals: dict[int, int] = {}
    for _row_month, category_id, spend, _count in report_queries.spend_by_month_and_category(
        session, first, after
    ):
        totals[category_id] = totals.get(category_id, 0) + spend
    current = store.amounts_by_category(session)
    suggestions: list[BudgetSuggestion] = []
    for category in session.scalars(select(Category).order_by(Category.sort_order, Category.id)):
        suggested = suggest_budget_minor(totals.get(category.id, 0))
        if suggested is not None:
            suggestions.append(
                BudgetSuggestion(
                    category_id=category.id,
                    name=category.name,
                    colour_index=category.colour_index,
                    suggested_minor=suggested,
                    current_minor=current.get(category.id),
                )
            )
    return suggestions
