"""Categories as the pages show them, and the ways to change them.

Reads return frozen dataclasses. Each change is one unit of work: it checks everything first, then
writes, then commits once (or rolls the whole thing back).
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import budgets as budget_store
from spend_tracker.db.repositories import rules as rule_store
from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.categories import choose_colour_index, clean_category_name
from spend_tracker.domain.errors import (
    CategoryNotFoundError,
    DuplicateCategoryError,
    InvalidColourError,
    OtherProtectedError,
    UnknownCategoryError,
)
from spend_tracker.domain.thresholds import CATEGORY_COLOUR_COUNT
from spend_tracker.services import rules

logger = logging.getLogger(__name__)

UP = "up"
DOWN = "down"


@dataclass(frozen=True, slots=True)
class CategoryChoice:
    """A category in a picker."""

    id: int
    name: str
    colour_index: int


@dataclass(frozen=True, slots=True)
class CategoryRow:
    id: int
    name: str
    colour_index: int
    transaction_count: int
    is_other: bool
    budget_minor: int | None = None  # the monthly budget, if the category has one


@dataclass(frozen=True, slots=True)
class DeletePrompt:
    """What the delete confirmation says: how much moves, and where it can go."""

    category_id: int
    name: str
    colour_index: int
    transaction_count: int  # as the page counts them (repayments are not counted)
    rule_count: int  # learned rules plus starter rules that resolve to this category
    targets: list[CategoryChoice]  # every other category, in order
    other_id: int  # the pre-selected target


def category_choices(session: Session) -> list[CategoryChoice]:
    """Every category in display order, for a picker."""
    return [
        CategoryChoice(row.id, row.name, row.colour_index)
        for row in session.execute(
            select(Category.id, Category.name, Category.colour_index).order_by(
                Category.sort_order, Category.id
            )
        )
    ]


def list_categories(session: Session) -> list[CategoryRow]:
    """Every category in ``sort_order`` with its transaction count (repayments are not counted)
    and its monthly budget, if it has one."""
    counts = transaction_queries.category_counts(session)
    budgets = budget_store.amounts_by_category(session)
    return [
        CategoryRow(
            id=category.id,
            name=category.name,
            colour_index=category.colour_index,
            transaction_count=counts.get(category.id, 0),
            is_other=category.is_other,
            budget_minor=budgets.get(category.id),
        )
        for category in session.scalars(select(Category).order_by(Category.sort_order, Category.id))
    ]


def get_category(session: Session, category_id: int) -> CategoryChoice:
    """Any category, Other included. ``CategoryNotFoundError`` when there is none."""
    found = session.get(Category, category_id)
    if found is None:
        raise CategoryNotFoundError
    return CategoryChoice(found.id, found.name, found.colour_index)


def suggested_colour_index(session: Session) -> int:
    """The colour a new category gets when none is chosen (first unused, else least used)."""
    used = list(session.scalars(select(Category.colour_index)))
    return choose_colour_index(used)


def get_editable_category(session: Session, category_id: int) -> CategoryChoice:
    """A category to rename or recolour. ``CategoryNotFoundError`` when there is none and
    ``OtherProtectedError`` for Other."""
    found = session.get(Category, category_id)
    if found is None:
        raise CategoryNotFoundError
    if found.is_other:
        raise OtherProtectedError
    return CategoryChoice(found.id, found.name, found.colour_index)


# -- add, rename, recolour ----------------------------------------------------------------------


def _check_colour(colour_index: int) -> int:
    if not 1 <= colour_index <= CATEGORY_COLOUR_COUNT:
        raise InvalidColourError
    return colour_index


def _check_unique(session: Session, name: str, *, excluding: int | None) -> None:
    clash = session.scalars(select(Category).where(Category.name_key == name.lower())).one_or_none()
    if clash is not None and clash.id != excluding:
        raise DuplicateCategoryError(clash.name)


def add_category(session: Session, name: str, colour_index: int | None) -> CategoryRow:
    """Add a category just before Other. ``colour_index`` of None takes the pre-chosen colour.

    Raises ``CategoryNameError``, ``DuplicateCategoryError`` or ``InvalidColourError`` and then
    changes nothing. One commit.
    """
    clean = clean_category_name(name)
    _check_unique(session, clean, excluding=None)
    colour = (
        suggested_colour_index(session) if colour_index is None else _check_colour(colour_index)
    )
    other = session.scalars(select(Category).where(Category.is_other)).one()
    category = Category(
        name=clean,
        name_key=clean.lower(),
        colour_index=colour,
        sort_order=other.sort_order,
        is_other=False,
    )
    other.sort_order += 1
    session.add(category)
    session.commit()
    logger.info("Category added: id %d", category.id)
    return CategoryRow(category.id, category.name, category.colour_index, 0, is_other=False)


def update_category(
    session: Session, category_id: int, name: str, colour_index: int
) -> CategoryChoice:
    """Rename and recolour a category. Changing only the case of its own name is allowed.

    Starter rules that point at it are pinned to it first, so they follow the rename and a later
    category given the old default name cannot take them. Other is refused. One commit.
    """
    category = session.get(Category, category_id)
    if category is None:
        raise CategoryNotFoundError
    if category.is_other:
        raise OtherProtectedError
    clean = clean_category_name(name)
    _check_unique(session, clean, excluding=category_id)
    colour = _check_colour(colour_index)

    rules.pin_starter_rules(session, category_id, category_id)
    category.name = clean
    category.name_key = clean.lower()
    category.colour_index = colour
    session.commit()
    logger.info("Category updated: id %d", category_id)
    return CategoryChoice(category.id, category.name, category.colour_index)


# -- delete -------------------------------------------------------------------------------------


def delete_prompt(session: Session, category_id: int) -> DeletePrompt:
    """What deleting this category would move, and the categories it could move to."""
    category = session.get(Category, category_id)
    if category is None:
        raise CategoryNotFoundError
    if category.is_other:
        raise OtherProtectedError
    choices = category_choices(session)
    other_id = session.scalars(select(Category.id).where(Category.is_other)).one()
    counts = transaction_queries.category_counts(session)
    return DeletePrompt(
        category_id=category.id,
        name=category.name,
        colour_index=category.colour_index,
        transaction_count=counts.get(category.id, 0),
        rule_count=rule_store.count_learned(session, category.id)
        + rules.starter_rule_count(session, category.id),
        targets=[choice for choice in choices if choice.id != category.id],
        other_id=other_id,
    )


def _remove_budgets(session: Session, category_id: int) -> None:
    """Delete the category's budget, in the same transaction as the category itself (no commit).

    The row would also go with the category through its foreign key, but SQLite only does that
    with foreign keys switched on, so it is removed explicitly."""
    budget_store.delete_for_category(session, category_id)


def delete_category(session: Session, category_id: int, move_to_id: int) -> None:
    """Delete a category, moving everything that points at it to ``move_to_id``.

    Its transactions (repayments too), its learned rules and its starter rules all move, its budget
    is removed, then the row goes: all in one database transaction with one commit. Other, an
    unknown category, and a target that is missing or is the category itself are refused before
    anything is written.
    """
    category = session.get(Category, category_id)
    if category is None:
        raise CategoryNotFoundError
    if category.is_other:
        raise OtherProtectedError
    target = session.get(Category, move_to_id)
    if target is None or target.id == category.id:
        raise UnknownCategoryError

    try:
        moved = transaction_queries.move_category(session, category.id, target.id)
        rule_store.move_learned(session, category.id, target.id)
        rules.pin_starter_rules(session, category.id, target.id)
        _remove_budgets(session, category.id)
        session.delete(category)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise
    logger.info("Category deleted: id %d, %d transactions moved", category_id, moved)


# -- order --------------------------------------------------------------------------------------


def _renumber(others_in_order: Sequence[Category], other: Category | None) -> None:
    ordered = [*others_in_order, *([other] if other is not None else [])]
    for position, category in enumerate(ordered, start=1):
        category.sort_order = position


def _split_other(session: Session) -> tuple[list[Category], Category | None]:
    everything = list(session.scalars(select(Category).order_by(Category.sort_order, Category.id)))
    other = next((category for category in everything if category.is_other), None)
    return [category for category in everything if not category.is_other], other


def reorder_categories(session: Session, ordered_ids: Sequence[int]) -> None:
    """Put the categories in this order; Other always stays last.

    Unknown ids are ignored, repeats count once, and any category not named keeps its old relative
    order after the named ones. One commit.
    """
    others, other = _split_other(session)
    by_id = {category.id: category for category in others}
    chosen: list[Category] = []
    for category_id in ordered_ids:
        category = by_id.pop(category_id, None)
        if category is not None:
            chosen.append(category)
    rest = [category for category in others if category.id in by_id]
    _renumber([*chosen, *rest], other)
    session.commit()


def move_category(session: Session, category_id: int, direction: str) -> None:
    """Move a category one place up or down among the others (a no-op at either end).

    ``CategoryNotFoundError`` for an unknown id, ``OtherProtectedError`` for Other. One commit."""
    others, other = _split_other(session)
    position = next((i for i, category in enumerate(others) if category.id == category_id), None)
    if position is None:
        if other is not None and other.id == category_id:
            raise OtherProtectedError
        raise CategoryNotFoundError
    step = {UP: -1, DOWN: 1}.get(direction, 0)
    swap_with = position + step
    if step and 0 <= swap_with < len(others):
        others[position], others[swap_with] = others[swap_with], others[position]
    _renumber(others, other)
    session.commit()
