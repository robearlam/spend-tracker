"""Changes to many transactions at once, from the Transactions list (ADR-013).

A selection is either the ticked ids or, with "all matching", every visible transaction matching
the posted dates and filters. A change happens completely or not at all.
"""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.errors import BulkStaleError
from spend_tracker.domain.periods import custom_period, parse_day
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import review

logger = logging.getLogger(__name__)

_MAX_DIGITS = 18  # any longer number does not fit SQLite's integers


@dataclass(frozen=True, slots=True)
class BulkSelection:
    """What the list's form posted about which rows, as text."""

    ids: tuple[str, ...]
    all_matching: bool
    date_from: str
    date_to: str
    search: str
    category: str
    kind: str
    total: str


@dataclass(frozen=True, slots=True)
class BulkResult:
    moved: int  # the selected non-repayments, including those already in the category
    skipped: int  # the selected repayments, which have no category
    category_id: int


def _number(text: str) -> int | None:
    """``text`` as a whole number if it is only ASCII digits and not too long, else None."""
    if len(text) <= _MAX_DIGITS and text.isascii() and text.isdigit():
        return int(text)
    return None


def _category(session: Session, text: str) -> int:
    """The id of the existing category ``text`` names, else ``BulkStaleError``."""
    number = _number(text)
    if number is None or session.get(Category, number) is None:
        raise BulkStaleError
    return number


def _filters(session: Session, selection: BulkSelection) -> TransactionFilters:
    """What was listed, from the posted text. ``BulkStaleError`` when any part is not usable."""
    date_range = None
    if selection.date_from or selection.date_to:
        period = custom_period(parse_day(selection.date_from), parse_day(selection.date_to))
        if period is None:
            raise BulkStaleError
        date_range = (period.start, period.end)
    category_id = _category(session, selection.category) if selection.category else None
    if selection.kind and selection.kind not in {str(t) for t in TransactionType}:
        raise BulkStaleError
    return TransactionFilters(
        date_range=date_range,
        search=selection.search.strip(),
        category_id=category_id,
        kind=selection.kind or None,
    )


def _resolve(session: Session, selection: BulkSelection) -> list[tuple[int, str, int]]:
    """``(id, type, category_id)`` of the selected transactions; empty when none is selected.

    Raises ``BulkStaleError`` when the posted values are not usable, an id is not a visible
    transaction, or (all matching) the number matching is no longer ``total``."""
    if not selection.ids and not selection.all_matching:
        return []
    filters = _filters(session, selection)
    if selection.all_matching:
        rows = queries.matching_rows(session, filters)
        if _number(selection.total) != len(rows):
            raise BulkStaleError
        return rows
    ids: set[int] = set()
    for text in selection.ids:
        number = _number(text)
        if number is None:
            raise BulkStaleError
        ids.add(number)
    rows = queries.visible_rows(session, sorted(ids))
    if len(rows) != len(ids):
        raise BulkStaleError
    return rows


def count_selected(session: Session, selection: BulkSelection) -> int:
    """How many transactions the selection covers, repayments included. Only reads.
    ``BulkStaleError`` as ``_resolve``."""
    return len(_resolve(session, selection))


def delete_selected(session: Session, selection: BulkSelection) -> int:
    """Delete every selected transaction; how many. One commit. 0 means nothing was selected.
    ``BulkStaleError`` means refused, and nothing has been written."""
    rows = _resolve(session, selection)
    if not rows:
        return 0
    deleted = queries.delete_visible(session, [row_id for row_id, _, _ in rows])
    session.commit()
    logger.info("Bulk delete: %d deleted", deleted)
    return deleted


def assign_category(session: Session, selection: BulkSelection, category: str) -> BulkResult | None:
    """Give every selected transaction that is not a repayment the chosen category, as the
    user's own choice. No rule or alias is made and ``reviewed`` is left alone. One commit.

    None means nothing was selected or no category chosen. ``BulkStaleError`` means refused;
    either way nothing has been written."""
    if not (selection.ids or selection.all_matching) or not category:
        return None
    category_id = _category(session, category)
    rows = _resolve(session, selection)
    if not rows:
        return None
    categorised = [row for row in rows if row[1] != TransactionType.REPAYMENT]
    changed = [row_id for row_id, _, current in categorised if current != category_id]
    queries.set_categories_by_user(session, changed, category_id)
    review.clear_resolved_flags(session)
    session.commit()
    result = BulkResult(
        moved=len(categorised),
        skipped=len(rows) - len(categorised),
        category_id=category_id,
    )
    logger.info(
        "Bulk category change: %d moved, %d skipped, category id %d",
        result.moved,
        result.skipped,
        category_id,
    )
    return result
