"""The transactions list (one timeframe at a time, filtered and paged) and the edit drawer."""

import datetime as dt
import logging
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Transaction
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.categorisation import CategorisedBy
from spend_tracker.domain.errors import (
    DateRangeError,
    SpendTrackerError,
    TransactionNotFoundError,
    UnknownCategoryError,
)
from spend_tracker.domain.merchant import normalise_merchant
from spend_tracker.domain.months import clamp_month, day_groups, month_bounds, month_of, shift_month
from spend_tracker.domain.periods import (
    Period,
    PeriodKind,
    PeriodParams,
    clamp_period,
    custom_period,
    next_period,
    parse_day,
    parse_year,
    period_containing,
    period_label,
    period_params,
    previous_period,
    requested_kind,
)
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.domain.transaction_edit import validate_edit
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import merchants, review, rules
from spend_tracker.services.categories import CategoryChoice, category_choices
from spend_tracker.services.paging import Pagination, build_pagination, empty_pagination
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OriginalValues:
    """What a transaction was when it was imported (shown for an edited one)."""

    date: dt.date
    amount_minor: int
    type: str
    merchant: str  # worked out from the printed description, without any alias


def _original(
    description: str, original_date: dt.date, original_amount: int, original_type: str
) -> OriginalValues:
    return OriginalValues(
        date=original_date,
        amount_minor=original_amount,
        type=original_type,
        merchant=normalise_merchant(description),
    )


@dataclass(frozen=True, slots=True)
class TransactionRow:
    id: int
    date: dt.date
    description: str  # as printed on the statement
    merchant: str
    amount_minor: int
    type: str
    category_name: str
    colour_index: int
    note: str | None
    edited: bool
    original: OriginalValues | None = None  # set for an edited transaction


@dataclass(frozen=True, slots=True)
class CategoryOption:
    id: int
    name: str


@dataclass(frozen=True, slots=True)
class MonthPicker:
    """Where the month picker points. ``month`` is None for "All months"; ``previous`` and
    ``next`` are None when that arrow is disabled."""

    month: str | None
    previous: str | None
    next: str | None


@dataclass(frozen=True, slots=True)
class TimeframeView:
    """The timeframe listed and where its controls lead (as address parameters)."""

    kind: PeriodKind
    period: Period | None  # None for all time
    params: PeriodParams  # names the listed timeframe
    previous: PeriodParams | None  # None when that arrow is disabled or there are no arrows
    next: PeriodParams | None
    choices: tuple[tuple[PeriodKind, PeriodParams], ...]  # the picker's links, in its order
    from_value: str  # the range inputs: the days listed, or what was typed and refused
    to_value: str
    range_error: str | None

    def label(self, date_format: str) -> str:
        """``All time``, the week, month or year; empty for a custom range."""
        if self.period is None:
            return "All time"
        if self.kind is PeriodKind.CUSTOM:
            return ""
        return period_label(self.period, date_format)


@dataclass(frozen=True, slots=True)
class TransactionList:
    rows: list[TransactionRow]
    month: str | None  # set only in month view
    all_months: bool  # all time
    picker: MonthPicker | None  # month and all time only; None too when there is no data
    timeframe: TimeframeView | None  # None when there are no transactions at all
    search: str
    category_id: int | None
    kind: str | None
    categories: list[CategoryOption]
    bulk_choices: list[CategoryChoice]  # the bulk bar's picker, with colours
    pagination: Pagination
    spend_minor: int
    has_any_transactions: bool

    @property
    def filtered(self) -> bool:
        """Whether a search, category or type narrows the list."""
        return bool(self.search) or self.category_id is not None or self.kind is not None

    @property
    def days(self) -> list[tuple[dt.date, list[TransactionRow]]]:
        """The page's rows grouped by day, for the phone's day headings."""
        return day_groups(self.rows, key=lambda row: row.date)


def _choices(
    session: Session, period: Period | None, first: dt.date, last: dt.date
) -> tuple[tuple[PeriodKind, PeriodParams], ...]:
    """Where each picker link leads: the period holding the last day of the one shown, else (when
    that has no transaction) the one of the nearest earlier transaction, else of the first."""
    anchor = period.last if period is not None else last
    choices: list[tuple[PeriodKind, PeriodParams]] = []
    for kind in (PeriodKind.WEEK, PeriodKind.MONTH, PeriodKind.YEAR):
        target = period_containing(kind, anchor)
        found = queries.latest_date_before(session, target.end)
        choices.append((kind, period_params(period_containing(kind, found or first))))
    choices.append((PeriodKind.ALL, (("month", str(PeriodKind.ALL)),)))
    custom = Period(
        PeriodKind.CUSTOM,
        period.start if period is not None else first,
        period.end if period is not None else last + dt.timedelta(days=1),
    )
    choices.append((PeriodKind.CUSTOM, period_params(custom)))
    return tuple(choices)


def _resolve_timeframe(
    session: Session,
    first: dt.date,
    last: dt.date,
    *,
    month: str | None,
    week: str | None,
    year: str | None,
    date_from: str | None,
    date_to: str | None,
    shown_from: str | None,
    shown_to: str | None,
) -> TimeframeView:
    """The timeframe to list for what the address asks, given data from ``first`` to ``last``."""
    kind = requested_kind(month, week, year, date_from, date_to)
    period: Period | None = None
    range_error: str | None = None

    if kind is PeriodKind.CUSTOM:
        start, end = parse_day(date_from), parse_day(date_to)
        period = custom_period(start, end)
        if period is None:
            if start is not None and end is not None:
                range_error = DateRangeError().message
            period = custom_period(parse_day(shown_from), parse_day(shown_to))
            if period is None:  # nothing to keep listing: the latest month, as the menu opens it
                kind, month, range_error = PeriodKind.MONTH, None, None

    if kind is PeriodKind.MONTH:
        period = Period(kind, *month_bounds(clamp_month(month, first, last)))
    elif kind in (PeriodKind.WEEK, PeriodKind.YEAR):
        if kind is PeriodKind.WEEK:
            asked = parse_day(week)
        else:
            number = parse_year(year)
            asked = dt.date(number, 1, 1) if number is not None else None
        period = clamp_period(period_containing(kind, asked or last), first, last)

    previous: PeriodParams | None = None
    following: PeriodParams | None = None
    if period is not None and kind is not PeriodKind.CUSTOM:
        if period.start > first:
            previous = period_params(previous_period(period))
        if period.end <= last:
            following = period_params(next_period(period))

    listed_first = period.start if period is not None else first
    listed_last = period.last if period is not None else last
    refused = range_error is not None
    return TimeframeView(
        kind=kind,
        period=period,
        params=period_params(period) if period is not None else (("month", str(kind)),),
        previous=previous,
        next=following,
        choices=_choices(session, period, first, last),
        from_value=(date_from or "") if refused else listed_first.isoformat(),
        to_value=(date_to or "") if refused else listed_last.isoformat(),
        range_error=range_error,
    )


def _month_picker(timeframe: TimeframeView, month: str | None) -> MonthPicker | None:
    """The month view's and all time's picker; the other timeframes have none."""
    if timeframe.kind is PeriodKind.ALL:
        return MonthPicker(month=None, previous=None, next=None)
    if month is None:
        return None
    return MonthPicker(
        month=month,
        previous=shift_month(month, -1) if timeframe.previous is not None else None,
        next=shift_month(month, 1) if timeframe.next is not None else None,
    )


def list_transactions(
    session: Session,
    *,
    month: str | None,
    search: str,
    category_id: int | None,
    kind: str | None,
    page: int,
    week: str | None = None,
    year: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    shown_from: str | None = None,
    shown_to: str | None = None,
) -> TransactionList:
    """The transactions to show for the asked timeframe, filters and page.

    ``date_from`` or ``date_to`` ask for a custom range, else ``week`` (any day of it), else
    ``year``, else ``month`` (``all`` is all time). ``shown_from`` and ``shown_to`` are the range
    listed when the range form was sent, which stays listed if the new one can't be used.

    Unusable input falls back instead of failing: an unknown month, week or year shows the latest
    one with data, an unknown category or type is ignored, and a page out of range is clamped.
    """
    choices = category_choices(session)
    categories = [CategoryOption(choice.id, choice.name) for choice in choices]
    resolved_category = category_id if category_id in {option.id for option in categories} else None
    resolved_kind = kind if kind in {str(t) for t in TransactionType} else None
    term = search.strip()

    span = queries.month_range(session)
    if span is None:
        return TransactionList(
            rows=[],
            month=None,
            all_months=False,
            picker=None,
            timeframe=None,
            search=term,
            category_id=resolved_category,
            kind=resolved_kind,
            categories=categories,
            bulk_choices=choices,
            pagination=empty_pagination(),
            spend_minor=0,
            has_any_transactions=False,
        )

    first, last = span
    timeframe = _resolve_timeframe(
        session,
        first,
        last,
        month=month,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    period = timeframe.period
    chosen = (
        month_of(period.start)
        if period is not None and timeframe.kind is PeriodKind.MONTH
        else None
    )
    filters = TransactionFilters(
        date_range=(period.start, period.end) if period is not None else None,
        search=term,
        category_id=resolved_category,
        kind=resolved_kind,
    )
    total, spend_minor = queries.count_and_spend(session, filters)
    page_count = max(1, math.ceil(total / TRANSACTIONS_PAGE_SIZE))
    pagination = build_pagination(page, page_count, total, TRANSACTIONS_PAGE_SIZE)
    offset = (pagination.page - 1) * TRANSACTIONS_PAGE_SIZE
    records = queries.list_page(session, filters, TRANSACTIONS_PAGE_SIZE, offset)

    return TransactionList(
        rows=[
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
                original=_original(
                    record.description,
                    record.original_date,
                    record.original_amount_minor,
                    record.original_type,
                )
                if record.edited
                else None,
            )
            for record in records
        ],
        month=chosen,
        all_months=timeframe.kind is PeriodKind.ALL,
        picker=_month_picker(timeframe, chosen),
        timeframe=timeframe,
        search=term,
        category_id=resolved_category,
        kind=resolved_kind,
        categories=categories,
        bulk_choices=choices,
        pagination=pagination,
        spend_minor=spend_minor,
        has_any_transactions=True,
    )


# -- the edit drawer ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EditView:
    """What the edit drawer shows for one transaction."""

    id: int
    description: str  # as printed on the statement
    merchant: str
    date: dt.date
    amount_minor: int
    type: str
    category_id: int
    category_name: str
    colour_index: int
    note: str
    categories: list[CategoryChoice]
    date_text: str  # ISO, for the date input
    amount_text: str  # major units, e.g. "45.35"
    edited: bool
    original: OriginalValues | None


@dataclass(frozen=True, slots=True)
class SaveResult:
    category_changed: bool
    rule_created: bool
    recategorised: int  # other transactions moved by the rule
    renamed: int = 0  # transactions renamed by "Yes" to the merchant question


@dataclass(frozen=True, slots=True)
class EditDetails:
    """The date, amount, type and merchant fields as the form sent them (text)."""

    date: str
    amount: str
    type: str
    merchant: str


class RenameNeedsAnswerError(SpendTrackerError):
    """The merchant changed and the question "rename all N?" has not been answered yet.

    Nothing has been saved. ``count`` is how many transactions carry the current merchant."""

    def __init__(self, current: str, new: str, count: int) -> None:
        super().__init__("Choose whether to rename every transaction from this merchant")
        self.current = current
        self.new = new
        self.count = count


def amount_text(amount_minor: int) -> str:
    """Hundredths as typed major units: ``4535`` is ``45.35``."""
    return f"{amount_minor // 100}.{amount_minor % 100:02d}"


def get_edit_view(session: Session, transaction_id: int) -> EditView:
    """The drawer's content. Raises ``TransactionNotFoundError`` for a missing id."""
    found = queries.get_transaction(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    choices = category_choices(session)
    current = next(choice for choice in choices if choice.id == found.category_id)
    return EditView(
        date_text=found.date.isoformat(),
        amount_text=amount_text(found.amount_minor),
        edited=found.edited,
        original=_original(
            found.original_description,
            found.original_date,
            found.original_amount_minor,
            found.original_type,
        )
        if found.edited
        else None,
        id=found.id,
        description=found.original_description,
        merchant=found.merchant,
        date=found.date,
        amount_minor=found.amount_minor,
        type=found.type,
        category_id=current.id,
        category_name=current.name,
        colour_index=current.colour_index,
        note=found.note or "",
        categories=choices,
    )


def newest_editable_id(session: Session) -> int | None:
    """The newest transaction that has an edit drawer, or None when there is none."""
    return queries.newest_editable_id(session)


def save_edit(
    session: Session,
    clock: Clock,
    transaction_id: int,
    *,
    category_id: int,
    note: str | None,
    remember_rule: bool,
    rule_keyword: str,
    details: EditDetails | None = None,
    rename: str | None = None,
) -> SaveResult:
    """Save the drawer: date, amount, type and merchant (``details``), the category and the note.

    ``details`` of None leaves those four alone. Changing the merchant needs ``rename``: ``all``
    renames every transaction from that merchant and future ones (an alias), ``one`` renames only
    this one; without it ``RenameNeedsAnswerError`` is raised and nothing changes. ``note`` of None
    keeps the note, an empty one clears it. A changed category is the user's own choice
    (``categorised_by = user``); unless ``remember_rule`` is off it also becomes a learned rule
    (``rule_keyword`` is its text; blank means the merchant) and the other transactions the rule
    matches are moved. An unchanged category never makes a rule. A repayment has no category.
    ``original_*`` is never written. One commit.

    Raises ``TransactionNotFoundError``, ``InvalidTransactionError``, ``UnknownCategoryError``,
    ``RuleValueTooLongError`` and ``RenameNeedsAnswerError``, and then changes nothing.
    """
    found = queries.get_transaction(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    validated = (
        validate_edit(details.date, details.amount, details.type, details.merchant, clock.today())
        if details is not None
        else None
    )
    new_type = str(validated.type) if validated is not None else found.type
    if new_type != TransactionType.REPAYMENT and session.get(Category, category_id) is None:
        raise UnknownCategoryError
    if remember_rule and new_type != TransactionType.REPAYMENT and category_id != found.category_id:
        rules.check_keyword_length(rule_keyword)  # before anything changes

    old_merchant = found.merchant
    if validated is not None and validated.merchant != old_merchant and rename is None:
        raise RenameNeedsAnswerError(
            old_merchant, validated.merchant, merchants.count_for_merchant(session, old_merchant)
        )

    previous_category = found.category_id
    old_type = found.type
    renamed = 0
    if validated is not None:
        if (
            validated.date,
            validated.amount_minor,
            str(validated.type),
            validated.merchant,
        ) != (found.date, found.amount_minor, found.type, found.merchant):
            found.edited = True
        found.date = validated.date
        found.amount_minor = validated.amount_minor
        found.type = str(validated.type)
        found.merchant = validated.merchant
        session.flush()
        if rename == "all" and validated.merchant != old_merchant:
            renamed = merchants.rename_all(session, clock, old_merchant, validated.merchant)
    _apply_type_change(session, found, old_type)

    if note is not None:
        found.note = note.strip() or None
    is_repayment = found.type == TransactionType.REPAYMENT
    changed = not is_repayment and previous_category != category_id
    created = False
    moved = 0
    if changed:
        change = rules.set_user_category(
            session,
            clock,
            found,
            category_id,
            remember_rule=remember_rule,
            keyword=rule_keyword,
            merchant_before=old_merchant,
        )
        created, moved = change.created, change.moved
    review.clear_resolved_flags(session)
    session.commit()
    if validated is not None:
        logger.info("Transaction edited: id %d, %d renamed", found.id, renamed)
    return SaveResult(
        category_changed=changed, rule_created=created, recategorised=moved, renamed=renamed
    )


def _apply_type_change(session: Session, found: Transaction, old_type: str) -> None:
    """What a change of type means for the category: a repayment is never categorised (Other,
    no rule); a transaction that stops being one is categorised by the rules, unless the user had
    chosen its category by hand."""
    if found.type == old_type:
        return
    if found.type == TransactionType.REPAYMENT:
        other_id = session.scalars(select(Category.id).where(Category.is_other)).one()
        found.category_id = other_id
        found.categorised_by = str(CategorisedBy.NONE)
        review.drop_flags(session, found.id)
    elif old_type == TransactionType.REPAYMENT and found.categorised_by != CategorisedBy.USER:
        assigned = rules.load_categoriser(session).assign(
            found.original_description, found.merchant, found.type
        )
        found.category_id = assigned.category_id
        found.categorised_by = str(assigned.categorised_by)
    session.flush()


def revert_edit(session: Session, transaction_id: int) -> None:
    """Put date, amount, type and merchant back to what was imported and clear ``edited``.

    The merchant is worked out again from the printed description (no alias). The category and the
    note are kept. One commit; ``TransactionNotFoundError`` for a missing id."""
    found = queries.get_transaction(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    old_type = found.type
    found.date = found.original_date
    found.amount_minor = found.original_amount_minor
    found.type = found.original_type
    found.merchant = normalise_merchant(found.original_description)
    found.edited = False
    session.flush()
    _apply_type_change(session, found, old_type)
    review.clear_resolved_flags(session)
    session.commit()
    logger.info("Transaction reverted: id %d", transaction_id)


def delete_transaction(session: Session, transaction_id: int) -> None:
    """Delete one transaction, whatever its type. One commit; ``TransactionNotFoundError`` for a
    missing id. Importing its statement again brings it back (it is no longer a duplicate)."""
    found = queries.get_transaction(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    queries.delete_transaction(session, found)
    session.commit()
    logger.info("Transaction deleted: id %d", transaction_id)


@dataclass(frozen=True, slots=True)
class DeletePrompt:
    id: int
    description: str
    date: dt.date
    amount_minor: int
    type: str


def get_delete_prompt(session: Session, transaction_id: int) -> DeletePrompt:
    """What the delete question shows. ``TransactionNotFoundError`` for a missing id."""
    found = queries.get_transaction(session, transaction_id)
    if found is None:
        raise TransactionNotFoundError
    return DeletePrompt(
        found.id, found.original_description, found.date, found.amount_minor, found.type
    )
