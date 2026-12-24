"""Review: flag payments that need a look after an import, and list them (PRD Feature 5).

``flag_batch`` runs inside ``confirm_import``'s unit of work and never commits. The reads here
return frozen dataclasses with the reasons already worded for the account's currency.
"""

import datetime as dt
import hashlib
import logging
import math
from bisect import bisect_left
from dataclasses import dataclass
from typing import ClassVar

from sqlalchemy.orm import Session

from spend_tracker.db.models import Category
from spend_tracker.db.repositories import flags as queries
from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.anomalies import (
    REASON_ORDER,
    UNCATEGORISED_KEPT,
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
from spend_tracker.domain.merchant import merchant_key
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
from spend_tracker.domain.transaction_type import TransactionType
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
    grouped: ClassVar[bool] = False

    @property
    def element_id(self) -> str:
        return f"review-card-{self.id}"

    @property
    def card_key(self) -> str:
        return _card_key(merchant_key(self.merchant))


def _card_key(key: str) -> str:
    """One merchant's card, single or group: the browser drops a card sent twice (ADR-012)."""
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _group_element_id(key: str) -> str:
    """Stable while the merchant has a group, whichever members it holds."""
    return f"review-group-{_card_key(key)}"


@dataclass(frozen=True, slots=True)
class ReviewGroup:
    """One card for a merchant with two or more open transactions (ADR-009)."""

    key: str  # the merchant key the members share
    merchant: str  # as the newest member spells it
    items: tuple[ReviewItem, ...]  # oldest first
    category_id: int | None  # None when the members' categories differ
    category_name: str  # empty when they differ
    colour_index: int
    note: str  # the members' shared note, else empty
    notes_match: bool
    total_minor: int  # refunds subtracted
    grouped: ClassVar[bool] = True

    @property
    def element_id(self) -> str:
        return _group_element_id(self.key)

    @property
    def card_key(self) -> str:
        return _card_key(self.key)

    @property
    def transaction_ids(self) -> tuple[int, ...]:
        return tuple(item.id for item in self.items)


Card = ReviewItem | ReviewGroup


@dataclass(frozen=True, slots=True)
class LoadPosition:
    """Where a load of the list ended: the newest open member of its last card (ADR-012)."""

    date: dt.date
    transaction_id: int


@dataclass(frozen=True, slots=True)
class ReviewPage:
    items: tuple[Card, ...]
    pagination: Pagination  # counts cards
    total: int  # counts transactions
    categories: list[CategoryChoice]
    page: int  # the number the card forms post back
    next_after: LoadPosition | None  # None when no card follows


@dataclass(frozen=True, slots=True)
class ReviewCard:
    """One card to re-render after a save that kept it in the list."""

    item: Card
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
    key: str  # the saved transaction's merchant key


@dataclass(frozen=True, slots=True)
class GroupSummary:
    """What the toast of a group save shows."""

    merchant: str
    count: int
    total_minor: int  # refunds subtracted
    note: str  # the note every saved transaction ends with, else empty


@dataclass(frozen=True, slots=True)
class GroupResult:
    """What saving a group card did. ``key`` is the newest saved transaction's merchant key."""

    reviewed: bool
    remaining: int
    key: str
    summary: GroupSummary
    transaction_ids: tuple[int, ...]  # the ones this save acted on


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
    """Flagged transactions not yet reviewed: the Review badge and the "To review" count."""
    return queries.unreviewed_count(session)


def _pager(session: Session, page: int) -> Pagination:
    """The pager over cards; ``page`` is clamped."""
    count = queries.open_card_count(session)
    page_count = max(1, math.ceil(count / REVIEW_PAGE_SIZE))
    return build_pagination(page, page_count, count, REVIEW_PAGE_SIZE)


def _offset(pagination: Pagination) -> int:
    return (pagination.page - 1) * REVIEW_PAGE_SIZE


def review_items(
    session: Session, currency: str, page: int, *, after: LoadPosition | None = None
) -> ReviewPage:
    """One load of review cards, newest first.

    Without ``after``, the cards of page ``page`` (clamped). With it, the next cards strictly
    below that position, and ``page`` is only the label the card forms post back."""
    money = get_currency(currency)
    pagination = _pager(session, page)
    if after is None:
        label, offset, before = pagination.page, _offset(pagination), None
    else:
        label, offset, before = max(page, 1), 0, (after.date, after.transaction_id)
    # One more than a load holds, to know whether another load follows.
    keys = queries.open_card_keys(session, REVIEW_PAGE_SIZE + 1, offset, before)
    more = len(keys) > REVIEW_PAGE_SIZE
    keys = keys[:REVIEW_PAGE_SIZE]
    cards = tuple(_cards(session, money, queries.open_members(session, keys), keys))
    next_after = None
    if more and cards:
        last = cards[-1]
        newest = last.items[-1] if isinstance(last, ReviewGroup) else last
        next_after = LoadPosition(newest.date, newest.id)
    return ReviewPage(
        items=cards,
        pagination=pagination,
        total=queries.unreviewed_count(session),
        categories=category_choices(session),
        page=label,
        next_after=next_after,
    )


def _by_key[Row: (queries.FlaggedTransaction, queries.OpenRow)](
    records: list[Row],
) -> dict[str, list[Row]]:
    members: dict[str, list[Row]] = {}
    for record in records:
        members.setdefault(merchant_key(record.merchant), []).append(record)
    return members


def _cards(
    session: Session,
    money: Currency,
    records: list[queries.FlaggedTransaction],
    keys: list[str],
) -> list[Card]:
    """The cards of these merchant keys, in ``keys`` order; a key with nothing open has none.
    ``records`` are the keys' open transactions, oldest first."""
    items = {item.id: item for item in _items(session, money, records)}
    members = _by_key(records)
    cards: list[Card] = []
    for key in keys:
        own = [items[record.id] for record in members.get(key, [])]
        if len(own) == 1:
            cards.append(own[0])
        elif own:
            cards.append(_group(key, own))
    return cards


def signed_amount(amount_minor: int, kind: str) -> int:
    """The amount as it counts towards a total: a refund is negative."""
    return -amount_minor if kind == TransactionType.REFUND else amount_minor


def _group(key: str, items: list[ReviewItem]) -> ReviewGroup:
    newest = items[-1]
    same_category = len({item.category_id for item in items}) == 1
    same_note = len({item.note for item in items}) == 1
    return ReviewGroup(
        key=key,
        merchant=newest.merchant,
        items=tuple(items),
        category_id=newest.category_id if same_category else None,
        category_name=newest.category_name if same_category else "",
        colour_index=newest.colour_index if same_category else 0,
        note=newest.note if same_note else "",
        notes_match=same_note,
        total_minor=sum(signed_amount(item.amount_minor, item.type) for item in items),
    )


def _items(
    session: Session, money: Currency, records: list[queries.FlaggedTransaction]
) -> tuple[ReviewItem, ...]:
    reasons: dict[int, list[Reason]] = {}
    for flag in queries.flags_for(session, [record.id for record in records]):
        code = str(FlagReason.UNCATEGORISED) if flag.code == UNCATEGORISED_KEPT else flag.code
        try:
            text = reason_text(FlagReason(code), flag.params, money)
        except (ValueError, KeyError, TypeError):
            logger.warning("Skipping unknown flag code %s", code)
            continue
        reasons.setdefault(flag.transaction_id, []).append(Reason(code, text))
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


def card_of(session: Session, currency: str, ids: list[int]) -> ReviewCard:
    """The card of the merchant of the newest of these transactions that is still open, with the
    category choices. ``TransactionNotFoundError`` when none of them is."""
    found = queries.open_transactions(session, ids)
    if not found:
        raise TransactionNotFoundError
    key = merchant_key(found[-1].merchant)
    records = queries.open_members(session, [key])
    [item] = _cards(session, get_currency(currency), records, [key])
    return ReviewCard(item=item, categories=category_choices(session))


@dataclass(frozen=True, slots=True)
class CardSnapshot:
    """What one card held: its element and each member's ``(id, category id)``."""

    element_id: str
    members: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class PageSnapshot:
    """The cards of the list (or of one page of it), by merchant key, in list order."""

    cards: dict[str, CardSnapshot]


@dataclass(frozen=True, slots=True)
class CardChanges:
    """What a save did to the cards of the snapshot."""

    saved: Card | None  # what the saved merchant now has open
    removed: tuple[str, ...]  # element ids of other cards that are gone
    changed: tuple[tuple[str, Card], ...]  # (old element id, the card as it is now)
    categories: list[CategoryChoice]


def _card_snapshot(key: str, records: list[queries.OpenRow]) -> CardSnapshot:
    members = tuple((record.id, record.category_id) for record in records)
    single = len(records) == 1
    element_id = f"review-card-{records[0].id}" if single else _group_element_id(key)
    return CardSnapshot(element_id, members)


def page_snapshot(session: Session, page: int | None = None) -> PageSnapshot:
    """Every open card and what each one holds, or only those on ``page`` (clamped like
    ``review_items``)."""
    if page is None:
        members = _by_key(queries.open_rows(session))
        keys = sorted(
            members, key=lambda key: (members[key][-1].date, members[key][-1].id), reverse=True
        )
    else:
        offset = _offset(_pager(session, page))
        keys = queries.open_card_keys(session, REVIEW_PAGE_SIZE, offset)
        members = _by_key(queries.open_rows(session, keys))
    return PageSnapshot({key: _card_snapshot(key, members[key]) for key in keys if key in members})


def card_changes(
    session: Session, currency: str, snapshot: PageSnapshot, saved_key: str
) -> CardChanges:
    """Compare the snapshot's cards with the database now. The saved merchant's card is returned
    as ``saved``, never as removed or changed. Reads only."""
    others = [key for key in snapshot.cards if key != saved_key]
    # Light rows of every open card: the list on screen can hold several loads.
    members = _by_key(queries.open_rows(session))
    removed = tuple(snapshot.cards[key].element_id for key in others if key not in members)
    changed = [
        key
        for key in others
        if key in members and _card_snapshot(key, members[key]) != snapshot.cards[key]
    ]
    wanted = [saved_key, *changed]
    records = queries.open_members(session, wanted)
    cards = {
        merchant_key(card.merchant): card
        for card in _cards(session, get_currency(currency), records, wanted)
    }
    return CardChanges(
        saved=cards.get(saved_key),
        removed=removed,
        changed=tuple((snapshot.cards[key].element_id, cards[key]) for key in changed),
        categories=category_choices(session),
    )


@dataclass(frozen=True, slots=True)
class DeleteQuestion:
    """What the delete question shows. The last four are the newest open transaction's."""

    element_id: str  # the merchant's card as it is now
    transaction_ids: tuple[int, ...]  # the ones still open
    count: int
    merchant: str
    description: str  # as printed on the statement
    date: dt.date
    amount_minor: int
    type: str


@dataclass(frozen=True, slots=True)
class DeleteResult:
    """What a delete removed. All but the count and total are the newest transaction's."""

    key: str  # merchant key
    merchant: str
    description: str
    count: int
    total_minor: int  # refunds subtracted


def delete_question(session: Session, ids: list[int]) -> DeleteQuestion:
    """What deleting those of ``ids`` still open would remove. Reads only.

    ``TransactionNotFoundError`` when none of them is."""
    found = queries.open_transactions(session, ids)
    if not found:
        raise TransactionNotFoundError
    newest = found[-1]
    key = merchant_key(newest.merchant)
    return DeleteQuestion(
        element_id=_card_snapshot(key, queries.open_rows(session, [key])).element_id,
        transaction_ids=tuple(row.id for row in found),
        count=len(found),
        merchant=newest.merchant,
        description=newest.original_description,
        date=newest.date,
        amount_minor=newest.amount_minor,
        type=newest.type,
    )


def delete_rows(session: Session, ids: list[int]) -> DeleteResult:
    """Permanently delete those of ``ids`` that are still open. One commit.

    Raises ``TransactionNotFoundError``, changing nothing, when none of them is."""
    found = queries.open_transactions(session, ids)
    if not found:
        raise TransactionNotFoundError
    newest = found[-1]
    result = DeleteResult(
        key=merchant_key(newest.merchant),
        merchant=newest.merchant,
        description=newest.original_description,
        count=len(found),
        total_minor=sum(signed_amount(row.amount_minor, row.type) for row in found),
    )
    transaction_queries.delete_visible(session, [row.id for row in found])
    session.commit()
    logger.info("Transactions deleted: %d", result.count)
    return result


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
    key = merchant_key(found.merchant)
    session.commit()
    logger.info("Review card saved: id %d, reviewed %s", transaction_id, done)
    return CardResult(
        reviewed=done, remaining=queries.unreviewed_count(session), summary=summary, key=key
    )


def update_group(
    session: Session,
    clock: Clock,
    ids: list[int],
    *,
    category_id: int | None,
    note: str | None,
    reviewed: bool,
    remember_rule: bool,
    rule_keyword: str,
) -> GroupResult:
    """Save a group card: one category, note and review for every one of ``ids`` still open.

    The rules of ``update_card`` apply to the group as a whole. A category that differs from any
    member's is set on all of them (one learned rule at most) and marks them all reviewed.
    ``note`` of None keeps each note; text replaces and a blank one clears them all. A save that
    reviews keeps the members' "couldn't categorise" flags, so ``undo_group`` can list them again.
    Nothing is changed when the category is unknown or the keyword is too long. One commit.

    Raises ``TransactionNotFoundError`` when none of ``ids`` is open, ``UnknownCategoryError``
    and ``RuleValueTooLongError``.
    """
    found = queries.open_transactions(session, ids)
    if not found:
        raise TransactionNotFoundError
    changed = category_id is not None and any(row.category_id != category_id for row in found)
    if changed:
        if session.get(Category, category_id) is None:
            raise UnknownCategoryError
        if remember_rule:
            rules.check_keyword_length(rule_keyword)
    if note is not None:
        for row in found:
            row.note = note.strip() or None
    merchant = found[-1].merchant
    done = reviewed or changed
    transaction_ids = tuple(row.id for row in found)
    if done:
        # Before the categories are set: that ends with the sweep of resolved flags.
        queries.keep_uncategorised(session, list(transaction_ids))
    if changed and category_id is not None:
        rules.set_user_categories(
            session,
            clock,
            found,
            category_id,
            remember_rule=remember_rule,
            keyword=rule_keyword,
            merchant=merchant,
            merchant_before=merchant,
        )
    if done:
        for row in found:
            row.reviewed = True
    notes = {row.note or "" for row in found}
    summary = GroupSummary(
        merchant=merchant,
        count=len(found),
        total_minor=sum(signed_amount(row.amount_minor, row.type) for row in found),
        note=notes.pop() if len(notes) == 1 else "",
    )
    session.commit()
    logger.info("Review group saved: %d transactions, reviewed %s", len(found), done)
    return GroupResult(
        reviewed=done,
        remaining=queries.unreviewed_count(session),
        key=merchant_key(merchant),
        summary=summary,
        transaction_ids=transaction_ids,
    )


def undo_group(session: Session, ids: list[int]) -> None:
    """Take a group back out of "reviewed": those of ``ids`` that are reviewed. Categories, notes
    and rules stay as they are.

    One commit. ``TransactionNotFoundError`` when none of ``ids`` is reviewed."""
    count = queries.unreview(session, ids)
    if not count:
        raise TransactionNotFoundError
    session.commit()
    logger.info("Review group undone: %d transactions", count)


def undo_reviewed(session: Session, transaction_id: int) -> None:
    """Take a transaction back out of "reviewed". Its category and any rule stay as they are.

    One commit. ``TransactionNotFoundError`` for an unknown id or one that is not reviewed."""
    found = transaction_queries.get_transaction(session, transaction_id)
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
