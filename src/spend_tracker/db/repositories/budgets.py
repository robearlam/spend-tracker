"""Budget queries: every category's monthly budget, set or replace one, and remove one."""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Budget, Category


@dataclass(frozen=True, slots=True)
class BudgetRecord:
    """A budget with the category it belongs to."""

    category_id: int
    name: str
    colour_index: int
    amount_minor: int


def all_budgets(session: Session) -> list[BudgetRecord]:
    """Every budget in category order (``sort_order``, then id): one query."""
    rows = session.execute(
        select(Category.id, Category.name, Category.colour_index, Budget.amount_minor)
        .join(Budget, Budget.category_id == Category.id)
        .order_by(Category.sort_order, Category.id)
    )
    return [BudgetRecord(int(row[0]), str(row[1]), int(row[2]), int(row[3])) for row in rows]


def amounts_by_category(session: Session) -> dict[int, int]:
    """Category id to budget (hundredths), for the categories that have one."""
    return {
        int(row[0]): int(row[1])
        for row in session.execute(select(Budget.category_id, Budget.amount_minor))
    }


def upsert(session: Session, category_id: int, amount_minor: int) -> None:
    """Give the category this budget, replacing any it had. Does not commit."""
    existing = session.scalar(select(Budget).where(Budget.category_id == category_id))
    if existing is None:
        session.add(Budget(category_id=category_id, amount_minor=amount_minor))
    else:
        existing.amount_minor = amount_minor


def delete_for_category(session: Session, category_id: int) -> None:
    """Remove the category's budget, if it has one. Does not commit."""
    session.execute(delete(Budget).where(Budget.category_id == category_id))
