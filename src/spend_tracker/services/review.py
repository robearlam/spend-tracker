"""Review: flag payments that need a look after an import, and list them (PRD Feature 5).

``flag_batch`` runs inside ``confirm_import``'s unit of work and never commits. The reads here
return frozen dataclasses with the reasons already worded for the account's currency.
"""

import datetime as dt
import logging
import math
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import flags as queries
from spend_tracker.domain.anomalies import REASON_ORDER, FlagReason, reason_summary, reason_text
from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.thresholds import REVIEW_PAGE_SIZE
from spend_tracker.services.paging import Pagination, build_pagination
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Reason:
    """One worded reason; the code picks the chip's icon."""

    code: str
    text: str


@dataclass(frozen=True, slots=True)
class ReviewItem:
    id: int
    description: str  # as printed on the statement
    merchant: str
    date: dt.date
    amount_minor: int
    type: str
    category_name: str
    colour_index: int
    reasons: tuple[Reason, ...]  # already worded


@dataclass(frozen=True, slots=True)
class ReviewPage:
    items: tuple[ReviewItem, ...]
    pagination: Pagination
    total: int


@dataclass(frozen=True, slots=True)
class FlagSummary:
    """The flags of one import: how many transactions, and one bullet per reason present."""

    total: int
    lines: tuple[str, ...]


def flag_batch(session: Session, clock: Clock, batch_id: int) -> int:
    """Flag the batch's transactions that need a look; returns how many were flagged.

    Today that is every purchase or refund no rule categorised. It adds rows to the caller's
    unit of work and does not commit. Calling it twice flags nothing twice.
    """
    uncategorised = queries.uncategorised_ids(session, batch_id)
    queries.add_flags(session, uncategorised, str(FlagReason.UNCATEGORISED), {}, clock.now())
    return len(uncategorised)


def unreviewed_count(session: Session) -> int:
    """Flagged transactions not yet reviewed: the Review badge and the number of cards."""
    return queries.unreviewed_count(session)


def review_items(session: Session, currency: str, page: int) -> ReviewPage:
    """One page of flagged, unreviewed transactions, newest first. ``page`` is clamped."""
    money = get_currency(currency)
    total = queries.unreviewed_count(session)
    page_count = max(1, math.ceil(total / REVIEW_PAGE_SIZE))
    pagination = build_pagination(page, page_count, total, REVIEW_PAGE_SIZE)
    offset = (pagination.page - 1) * REVIEW_PAGE_SIZE
    records = queries.unreviewed_page(session, REVIEW_PAGE_SIZE, offset)

    reasons: dict[int, list[Reason]] = {}
    for flag in queries.flags_for(session, [record.id for record in records]):
        text = reason_text(FlagReason(flag.code), flag.params, money)
        reasons.setdefault(flag.transaction_id, []).append(Reason(flag.code, text))
    return ReviewPage(
        items=tuple(
            ReviewItem(
                id=record.id,
                description=record.description,
                merchant=record.merchant,
                date=record.date,
                amount_minor=record.amount_minor,
                type=record.type,
                category_name=record.category_name,
                colour_index=record.colour_index,
                reasons=tuple(reasons.get(record.id, ())),
            )
            for record in records
        ),
        pagination=pagination,
        total=total,
    )


def batch_flag_summary(session: Session, batch_id: int) -> FlagSummary:
    """What the import-done page says about the batch's flags."""
    counts = dict(queries.batch_code_counts(session, batch_id))
    lines = tuple(
        reason_summary(code, counts[str(code)]) for code in REASON_ORDER if counts.get(str(code))
    )
    total = queries.batch_flagged_total(session, batch_id) if lines else 0
    return FlagSummary(total=total, lines=lines)
