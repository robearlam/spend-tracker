"""Review: flag payments that need a look after an import, and list them (PRD Feature 5).

``flag_batch`` runs inside ``confirm_import``'s unit of work and never commits. The reads here
return frozen dataclasses with the reasons already worded for the account's currency.
"""

import datetime as dt
import logging
import math
from bisect import bisect_left
from dataclasses import dataclass

from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Transaction
from spend_tracker.db.repositories import flags as queries
from spend_tracker.domain.anomalies import (
    REASON_ORDER,
    FlagReason,
    has_history,
    is_new_merchant_over,
    is_unusual_amount,
    median,
    median_window_start,
    reason_summary,
    reason_text,
)
from spend_tracker.domain.currencies import Currency, get_currency
from spend_tracker.domain.errors import TransactionNotFoundError, UnknownCategoryError
from spend_tracker.domain.recurring import (
    is_price_change,
    latest_recurring_amount,
    percent_change,
)
from spend_tracker.domain.thresholds import (
    ANOMALY_AMOUNT_MULTIPLE,
    NEW_MERCHANT_MIN_MINOR,
    RECURRING_MIN_CHARGES,
    REVIEW_PAGE_SIZE,
)
from spend_tracker.services import rules
from spend_tracker.services.categories import CategoryChoice, category_choices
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
    category_id: int
    note: str  # empty when there is none


@dataclass(frozen=True, slots=True)
class ReviewPage:
    items: tuple[ReviewItem, ...]
    pagination: Pagination
    total: int
    categories: list[CategoryChoice]


@dataclass(frozen=True, slots=True)
class ReviewCard:
    """One card to re-render after a save that kept it in the list."""

    item: ReviewItem
    categories: list[CategoryChoice]


@dataclass(frozen=True, slots=True)
class ReviewedSummary:
    """What the "Marked reviewed" toast shows."""

    description: str
    amount_minor: int
    type: str
    note: str  # empty when there is none


@dataclass(frozen=True, slots=True)
class CardResult:
    """What saving a card did: whether it left the list, how many cards remain, the toast text."""

    reviewed: bool
    remaining: int
    summary: ReviewedSummary


@dataclass(frozen=True, slots=True)
class FlagSummary:
    """The flags of one import: how many transactions, and one bullet per reason present."""

    total: int
    lines: tuple[str, ...]


def flag_batch(session: Session, clock: Clock, batch_id: int) -> int:
    """Flag the batch's transactions that need a look; returns how many were newly flagged.

    A purchase or refund no rule categorised is always flagged. A purchase far above its
    category's usual amount, or a first payment to a merchant over the limit, is flagged only once
    the database holds three months of history before it. It adds rows to the caller's unit of
    work and does not commit. Calling it twice flags nothing twice.
    """
    now = clock.now()
    flagged: set[int] = set()
    uncategorised = queries.uncategorised_ids(session, batch_id)
    queries.add_flags(session, uncategorised, str(FlagReason.UNCATEGORISED), {}, now)
    flagged.update(uncategorised)

    earliest = queries.earliest_transaction_date(session)
    candidates = [
        purchase
        for purchase in queries.batch_purchases(session, batch_id)
        if has_history(earliest, purchase.date)
    ]
    if candidates:
        existing = queries.flagged_pairs(session, batch_id)
        unusual = _unusual_amounts(session, candidates)
        by_category: dict[str, list[int]] = {}
        for purchase in unusual:
            if (purchase.id, str(FlagReason.UNUSUAL_AMOUNT)) not in existing:
                by_category.setdefault(purchase.category_name, []).append(purchase.id)
        for name, ids in by_category.items():
            params: dict[str, int | str] = {"category": name, "multiple": ANOMALY_AMOUNT_MULTIPLE}
            queries.add_flags(session, ids, str(FlagReason.UNUSUAL_AMOUNT), params, now)
            flagged.update(ids)
        new_merchant = [
            purchase.id
            for purchase in _new_merchants(session, batch_id, candidates)
            if (purchase.id, str(FlagReason.NEW_MERCHANT)) not in existing
        ]
        queries.add_flags(
            session,
            new_merchant,
            str(FlagReason.NEW_MERCHANT),
            {"threshold_minor": NEW_MERCHANT_MIN_MINOR},
            now,
        )
        flagged.update(new_merchant)
        by_change: dict[int, list[int]] = {}
        for transaction_id, change in _price_changes(session, batch_id, candidates):
            if (transaction_id, str(FlagReason.PRICE_CHANGE)) not in existing:
                by_change.setdefault(change, []).append(transaction_id)
        for change, ids in by_change.items():
            queries.add_flags(
                session, ids, str(FlagReason.PRICE_CHANGE), {"change_percent": change}, now
            )
            flagged.update(ids)
    return len(flagged)


def _unusual_amounts(
    session: Session, candidates: list[queries.BatchPurchase]
) -> list[queries.BatchPurchase]:
    """The candidates well above the median of their category's purchases in the year before."""
    history = queries.category_purchase_history(
        session,
        sorted({purchase.category_id for purchase in candidates}),
        median_window_start(candidates[0].date),
        candidates[-1].date,
    )
    dates = {category: [day for day, _ in rows] for category, rows in history.items()}
    unusual: list[queries.BatchPurchase] = []
    for purchase in candidates:
        rows = history.get(purchase.category_id, [])
        days = dates.get(purchase.category_id, [])
        low = bisect_left(days, median_window_start(purchase.date))
        high = bisect_left(days, purchase.date)
        if low == high:
            continue
        usual = median([amount for _, amount in rows[low:high]])
        if is_unusual_amount(purchase.amount_minor, usual):
            unusual.append(purchase)
    return unusual


def _new_merchants(
    session: Session, batch_id: int, candidates: list[queries.BatchPurchase]
) -> list[queries.BatchPurchase]:
    """The candidates that are their merchant's first payment ever, over the limit."""
    if not any(purchase.amount_minor > NEW_MERCHANT_MIN_MINOR for purchase in candidates):
        return []
    first = queries.first_positions(session, batch_id, NEW_MERCHANT_MIN_MINOR)
    return [
        purchase
        for purchase in candidates
        if is_new_merchant_over(
            purchase.amount_minor, first.get(purchase.merchant) == (purchase.date, purchase.id)
        )
    ]


def _price_changes(
    session: Session, batch_id: int, candidates: list[queries.BatchPurchase]
) -> list[tuple[int, int]]:
    """``(transaction id, signed percent)`` of each candidate whose merchant is recurring and
    whose amount moved more than the limit from the merchant's latest earlier charge."""
    history = queries.merchant_purchase_history(session, batch_id)
    keys = {merchant: [(day, id_) for day, id_, _ in rows] for merchant, rows in history.items()}
    found: list[tuple[int, int]] = []
    for purchase in candidates:
        rows = history.get(purchase.merchant)
        if rows is None:
            continue
        position = bisect_left(keys[purchase.merchant], (purchase.date, purchase.id))
        recent = rows[max(0, position - RECURRING_MIN_CHARGES) : position]
        earlier = [(day, amount) for day, _, amount in recent]
        usual = latest_recurring_amount(earlier)
        if usual is None or usual <= 0 or not is_price_change(purchase.amount_minor, usual):
            continue
        found.append((purchase.id, percent_change(purchase.amount_minor, usual)))
    return found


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
    return ReviewPage(
        items=_items(session, money, records),
        pagination=pagination,
        total=total,
        categories=category_choices(session),
    )


def _items(
    session: Session, money: Currency, records: list[queries.FlaggedTransaction]
) -> tuple[ReviewItem, ...]:
    reasons: dict[int, list[Reason]] = {}
    for flag in queries.flags_for(session, [record.id for record in records]):
        try:
            text = reason_text(FlagReason(flag.code), flag.params, money)
        except (ValueError, KeyError, TypeError):
            logger.warning("Skipping unknown flag code %s", flag.code)
            continue
        reasons.setdefault(flag.transaction_id, []).append(Reason(flag.code, text))
    return tuple(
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
            category_id=record.category_id,
            note=record.note or "",
        )
        for record in records
    )


def review_card(session: Session, currency: str, transaction_id: int) -> ReviewCard:
    """One card with the category choices. ``TransactionNotFoundError`` unless it is still open
    (flagged and not reviewed)."""
    record = queries.unreviewed_one(session, transaction_id)
    if record is None:
        raise TransactionNotFoundError
    [item] = _items(session, get_currency(currency), [record])
    return ReviewCard(item=item, categories=category_choices(session))


@dataclass(frozen=True, slots=True)
class PageSnapshot:
    """The cards on one page of the list and the category each one had."""

    ids: tuple[int, ...]
    categories: dict[int, int]


@dataclass(frozen=True, slots=True)
class SiblingChanges:
    """After a save, which snapshot cards are no longer open and which now have another category."""

    removed: tuple[int, ...]
    changed: tuple[int, ...]


def page_snapshot(session: Session, page: int) -> PageSnapshot:
    """The ids and category ids of the cards on ``page`` (clamped like ``review_items``)."""
    total = queries.unreviewed_count(session)
    page_count = max(1, math.ceil(total / REVIEW_PAGE_SIZE))
    number = min(max(page, 1), page_count)
    records = queries.unreviewed_page(session, REVIEW_PAGE_SIZE, (number - 1) * REVIEW_PAGE_SIZE)
    return PageSnapshot(
        ids=tuple(record.id for record in records),
        categories={record.id: record.category_id for record in records},
    )


def sibling_changes(session: Session, snapshot: PageSnapshot, exclude_id: int) -> SiblingChanges:
    """Compare the snapshot's cards (except ``exclude_id``) with the database now. Reads only."""
    others = [id_ for id_ in snapshot.ids if id_ != exclude_id]
    now_open = queries.open_category_ids(session, others)
    removed = tuple(id_ for id_ in others if id_ not in now_open)
    changed = tuple(
        id_ for id_ in others if id_ in now_open and now_open[id_] != snapshot.categories[id_]
    )
    return SiblingChanges(removed=removed, changed=changed)


def drop_flags(session: Session, transaction_id: int) -> int:
    """Remove every flag of one transaction (it became a repayment). Does not commit."""
    return queries.delete_for_transaction(session, transaction_id)


def clear_resolved_flags(session: Session) -> int:
    """Drop the "couldn't categorise" flag of every transaction that now has a category; how many.

    The one sweep every categorising write ends with. Flushes nothing and does not commit."""
    return queries.clear_resolved_uncategorised(session)


def update_card(
    session: Session,
    clock: Clock,
    transaction_id: int,
    *,
    category_id: int | None,
    note: str | None,
    reviewed: bool,
    remember_rule: bool,
    rule_keyword: str,
) -> CardResult:
    """Save one review card: its category, its note, and whether it is reviewed.

    ``category_id`` of None, or the current one, leaves the category alone. A different category
    is the user's own choice (``rules.set_user_category``: a learned rule unless ``remember_rule``
    is off) and also marks the card reviewed, as does ``reviewed``. ``note`` of None keeps the note
    and a blank one clears it. Nothing is changed when the category is unknown or the keyword is
    too long. One commit.

    Raises ``TransactionNotFoundError`` unless the card is open, ``UnknownCategoryError`` and
    ``RuleValueTooLongError``.
    """
    found = queries.flagged_transaction(session, transaction_id, reviewed=False)
    if found is None:
        raise TransactionNotFoundError
    changed = category_id is not None and category_id != found.category_id
    if changed:
        if session.get(Category, category_id) is None:
            raise UnknownCategoryError
        if remember_rule:
            rules.check_keyword_length(rule_keyword)
    if note is not None:
        found.note = note.strip() or None
    if changed and category_id is not None:
        rules.set_user_category(
            session,
            clock,
            found,
            category_id,
            remember_rule=remember_rule,
            keyword=rule_keyword,
            merchant_before=found.merchant,
        )
    done = reviewed or changed
    if done:
        found.reviewed = True
    summary = ReviewedSummary(
        description=found.original_description,
        amount_minor=found.amount_minor,
        type=found.type,
        note=found.note or "",
    )
    session.commit()
    logger.info("Review card saved: id %d, reviewed %s", transaction_id, done)
    return CardResult(reviewed=done, remaining=queries.unreviewed_count(session), summary=summary)


def undo_reviewed(session: Session, transaction_id: int) -> None:
    """Take a transaction back out of "reviewed". Its category and any rule stay as they are.

    One commit. ``TransactionNotFoundError`` for an unknown id or one that is not reviewed."""
    found = session.get(Transaction, transaction_id)
    if found is None or not found.reviewed:
        raise TransactionNotFoundError
    found.reviewed = False
    session.commit()
    logger.info("Review undone: id %d", transaction_id)


def batch_flag_summary(session: Session, batch_id: int) -> FlagSummary:
    """What the import-done page says about the batch's flags."""
    counts = dict(queries.batch_code_counts(session, batch_id))
    lines = tuple(
        reason_summary(code, counts[str(code)]) for code in REASON_ORDER if counts.get(str(code))
    )
    total = queries.batch_flagged_total(session, batch_id) if lines else 0
    return FlagSummary(total=total, lines=lines)
