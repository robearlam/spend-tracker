"""Categories as the pages show them: in order, with how many transactions each holds."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import transactions as transaction_queries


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
    """Every category in ``sort_order`` with its transaction count (repayments are not counted)."""
    counts = transaction_queries.category_counts(session)
    return [
        CategoryRow(
            id=category.id,
            name=category.name,
            colour_index=category.colour_index,
            transaction_count=counts.get(category.id, 0),
            is_other=category.is_other,
        )
        for category in session.scalars(select(Category).order_by(Category.sort_order, Category.id))
    ]
