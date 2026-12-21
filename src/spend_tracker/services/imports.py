"""Import use cases: read uploaded statements into a preview, then confirm, cancel or look back.

Nothing is saved to ``transaction`` before ``confirm_import``. PDF bytes are parsed in memory,
one file at a time, and dropped; only parsed rows wait in ``pending_import`` (ADR-004).
"""

import datetime as dt
import logging
import secrets
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, delete, insert, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, ImportBatch, PendingImport, Transaction
from spend_tracker.db.repositories import layouts as layout_store
from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.categorisation import CategorisedBy
from spend_tracker.domain.duplicates import RowKey, duplicate_flags, row_key
from spend_tracker.domain.errors import (
    CorrectionNotApplicableError,
    EmptyRereadError,
    ImportNotFoundError,
    NoFilesError,
    NotAPdfError,
    NothingToImportError,
    PreviewExpiredError,
    TooManyFilesError,
    UnreadablePdfError,
)
from spend_tracker.domain.merchant import apply_alias, normalise_merchant
from spend_tracker.domain.statement_reader import (
    DateChoice,
    ExtractedDocument,
    ExtractedPage,
    LayoutOverride,
    ReaderOptions,
    StatementReadResult,
    StatementTotals,
    TotalsMismatch,
    check_totals,
    layout_signature,
    read_statement,
)
from spend_tracker.domain.thresholds import MAX_UPLOAD_FILES, PENDING_IMPORT_MINUTES
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import merchants, review, rules
from spend_tracker.services.ports import Clock, PdfExtractor

logger = logging.getLogger(__name__)

PDF_HEADER = b"%PDF-"
_PREVIEW_ID_BYTES = 18  # token_urlsafe(18) is 24 characters, inside the 32 of the column


@dataclass(frozen=True, slots=True)
class StatementUpload:
    name: str
    content: bytes


@dataclass(frozen=True, slots=True)
class DisplaySettings:
    """How the account wants money and dates shown."""

    currency: str
    date_format: str


@dataclass(frozen=True, slots=True)
class CategoryTag:
    """A category as a tag shows it: its name and the palette index of its colour."""

    id: int
    name: str
    colour_index: int


@dataclass(frozen=True, slots=True)
class PreviewRow:
    """A row to import. ``category`` is the one the rules give it now; it is worked out when the
    preview is shown and again at confirm, never stored in the pending import."""

    date: dt.date
    description: str
    amount_minor: int
    type: TransactionType
    merchant: str
    category: CategoryTag | None = None
    categorised_by: CategorisedBy = CategorisedBy.NONE


@dataclass(frozen=True, slots=True)
class PreviewLine:
    """A line the reader found but could not turn into a transaction."""

    page: int
    text: str


@dataclass(frozen=True, slots=True)
class PreviewInterpretation:
    """How the reader understood a statement, in plain terms."""

    date_column: str  # "earlier" or "later"
    two_dates_seen: bool
    balance_column_found: bool
    credit_notations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HeldReading:
    """What a pending import keeps of a file so it can be re-read without the PDF: its text
    lines (no tables), layout signature, the statement's printed totals, the override used for
    the last read and the fields the user corrected (stored as a layout on confirm)."""

    pages: tuple[tuple[int, tuple[str, ...]], ...]
    signature: str | None
    totals: StatementTotals
    override: LayoutOverride
    corrections: LayoutOverride


@dataclass(frozen=True, slots=True)
class PreviewFile:
    name: str
    unreadable: bool
    period: tuple[dt.date, dt.date] | None = None
    interpretation: PreviewInterpretation | None = None
    rows: list[PreviewRow] = field(default_factory=list)
    unreadable_lines: list[PreviewLine] = field(default_factory=list)
    warnings: list[TotalsMismatch] = field(default_factory=list)
    held: HeldReading | None = None
    duplicates: list[PreviewRow] = field(default_factory=list)  # rows already in the database
    layout_stored: bool = False  # a layout is stored for this file's header row (not persisted)


@dataclass(frozen=True, slots=True)
class PreviewView:
    """What the preview page shows. ``preview_id`` is None when nothing could be read."""

    preview_id: str | None
    files: list[PreviewFile]

    @property
    def readable_files(self) -> list[PreviewFile]:
        return [file for file in self.files if not file.unreadable]

    @property
    def to_import_count(self) -> int:
        return sum(len(file.rows) for file in self.files)

    @property
    def duplicate_count(self) -> int:
        return sum(len(file.duplicates) for file in self.files)

    @property
    def unreadable_line_count(self) -> int:
        return sum(len(file.unreadable_lines) for file in self.files)

    @property
    def purchases_minor(self) -> int:
        return sum(
            row.amount_minor
            for file in self.files
            for row in file.rows
            if row.type == TransactionType.PURCHASE
        )

    @property
    def refund_count(self) -> int:
        return self._count(TransactionType.REFUND)

    @property
    def repayment_count(self) -> int:
        return self._count(TransactionType.REPAYMENT)

    def _count(self, kind: TransactionType) -> int:
        return sum(1 for file in self.files for row in file.rows if row.type == kind)


@dataclass(frozen=True, slots=True)
class MonthSpend:
    year_month: str  # YYYY-MM
    spend_minor: int


@dataclass(frozen=True, slots=True)
class ImportSummary:
    batch_id: int
    imported_count: int
    file_names: list[str]
    spend_minor: int
    months: list[MonthSpend]
    repayments_minor: int


@dataclass(frozen=True, slots=True)
class RecentImport:
    batch_id: int
    imported_on: dt.date
    statement_count: int
    period: tuple[dt.date, dt.date] | None
    imported_count: int


@dataclass(frozen=True, slots=True)
class ImportHistoryItem:
    """One import as Import history lists it. The counts are the ones saved with the import."""

    batch_id: int
    created_at: dt.datetime
    file_names: tuple[str, ...]
    period: tuple[dt.date, dt.date] | None
    imported_count: int
    duplicate_count: int


@dataclass(frozen=True, slots=True)
class DeleteImportPrompt:
    """What "Delete this import" asks about: the transactions that would go are counted live."""

    batch_id: int
    created_at: dt.datetime
    file_names: tuple[str, ...]
    transaction_count: int


def display_settings(session: Session) -> DisplaySettings:
    """The account's currency and date format (the account exists: pages are behind login)."""
    account = session.scalars(select(Account).limit(1)).one()
    return DisplaySettings(currency=account.currency, date_format=account.date_format)


# -- reading uploads ----------------------------------------------------------------------------


def _stored_override(session: Session, signature: str | None) -> LayoutOverride:
    """What the user taught us about statements with this header row (nothing without one)."""
    layout = layout_store.find_by_signature(session, signature) if signature else None
    if layout is None:
        return LayoutOverride()
    return LayoutOverride(
        date_choice=DateChoice(layout.date_choice) if layout.date_choice else None,
        has_balance_column=layout.has_balance_column,
    )


def _read_one(
    session: Session, extractor: PdfExtractor, upload: StatementUpload, options: ReaderOptions
) -> PreviewFile:
    if not upload.content.startswith(PDF_HEADER):
        raise NotAPdfError(upload.name)
    try:
        document = extractor.extract(upload.name, upload.content)
    except UnreadablePdfError:
        return PreviewFile(name=upload.name, unreadable=True)
    signature = layout_signature(document, options.date_format)
    override = _stored_override(session, signature)
    return _read_document(upload.name, document, signature, override, LayoutOverride(), options)


def _read_document(
    name: str,
    document: ExtractedDocument,
    signature: str | None,
    override: LayoutOverride,
    corrections: LayoutOverride,
    options: ReaderOptions,
) -> PreviewFile:
    """Read a document with an override; the file keeps its lines so it can be read again."""
    result = read_statement(document, replace(options, layout_override=override))
    if not result.transactions:
        return PreviewFile(name=name, unreadable=True)
    held = HeldReading(
        pages=tuple((page.number, tuple(page.lines)) for page in document.pages),
        signature=signature,
        totals=result.totals,
        override=override,
        corrections=corrections,
    )
    return _file_from_result(name, result, held)


def _warnings(totals: StatementTotals, rows: Iterable[PreviewRow]) -> list[TotalsMismatch]:
    """Where the extracted purchases or credits differ from the totals the statement prints."""
    purchases = 0
    credits = 0
    for row in rows:
        if row.type == TransactionType.PURCHASE:
            purchases += row.amount_minor
        else:
            credits += row.amount_minor  # refunds and repayments
    return check_totals(totals, purchases, credits)


def _file_from_result(name: str, result: StatementReadResult, held: HeldReading) -> PreviewFile:
    interpretation = result.interpretation
    rows = [
        PreviewRow(
            date=t.date,
            description=t.description,
            amount_minor=t.amount_minor,
            type=t.type,
            merchant=normalise_merchant(t.description),
        )
        for t in result.transactions
    ]
    return PreviewFile(
        name=name,
        unreadable=False,
        period=(result.period.start, result.period.end) if result.period else None,
        interpretation=PreviewInterpretation(
            date_column=str(interpretation.date_column),
            two_dates_seen=interpretation.two_dates_seen,
            balance_column_found=interpretation.balance_column_found,
            credit_notations=tuple(str(n) for n in interpretation.credit_notations),
        ),
        rows=rows,
        unreadable_lines=[PreviewLine(line.page_number, line.text) for line in result.unreadable],
        warnings=_warnings(held.totals, rows),
        held=held,
    )


def _tag(row: PreviewRow) -> CategoryTag:
    """The category of a row that has been through ``_classify``."""
    if row.category is None:
        raise ValueError("A row must be classified before it is saved")
    return row.category


def _delete_pending(session: Session, *conditions: ColumnElement[bool]) -> int:
    """Delete the pending imports matching ``conditions``; how many rows went."""
    result = cast("CursorResult[Any]", session.execute(delete(PendingImport).where(*conditions)))
    return result.rowcount


def _purge_expired(session: Session, clock: Clock) -> None:
    purged = _delete_pending(session, PendingImport.expires_at <= clock.now())
    if purged:
        logger.info("Purged %d expired previews", purged)


def _classify(session: Session, files: list[PreviewFile]) -> list[PreviewFile]:
    """Split each readable file's rows into new ones and duplicates of stored transactions.

    Rows are taken in file order then row order; for N identical rows against M stored, the
    first M (in that order) are the duplicates.
    """
    keyed = [
        (file_index, row, row_key(row.date, row.amount_minor, row.description))
        for file_index, file in enumerate(files)
        if not file.unreadable
        for row in file.rows
    ]
    if not keyed:
        return files
    dates = [key[0] for _, _, key in keyed]
    existing: dict[RowKey, int] = {}
    for date, amount_minor, description, count in transaction_queries.original_row_counts(
        session, min(dates), max(dates)
    ):
        key = row_key(date, amount_minor, description)
        existing[key] = existing.get(key, 0) + count
    flags = duplicate_flags([key for _, _, key in keyed], existing)

    categoriser = rules.load_categoriser(session)
    aliases = merchants.load_alias_map(session)
    fresh: dict[int, list[PreviewRow]] = {}
    skipped: dict[int, list[PreviewRow]] = {}
    for (file_index, row, _), is_duplicate in zip(keyed, flags, strict=True):
        if is_duplicate:
            skipped.setdefault(file_index, []).append(row)
            continue
        merchant = apply_alias(row.merchant, aliases)
        assigned = categoriser.assign(row.description, merchant, row.type)
        fresh.setdefault(file_index, []).append(
            replace(
                row,
                merchant=merchant,
                category=CategoryTag(assigned.category_id, assigned.name, assigned.colour_index),
                categorised_by=assigned.categorised_by,
            )
        )
    return [
        file
        if file.unreadable
        else replace(file, rows=fresh.get(index, []), duplicates=skipped.get(index, []))
        for index, file in enumerate(files)
    ]


def preview_import(
    session: Session,
    clock: Clock,
    extractor: PdfExtractor,
    uploads: Iterable[StatementUpload],
) -> PreviewView:
    """Read each upload (one at a time) and keep the parsed rows for a later confirm.

    ``uploads`` may be a generator: each file's bytes are dropped before the next is asked for.
    Raises ``NotAPdfError``, ``TooManyFilesError`` or ``NoFilesError`` and then saves nothing.
    With no readable file the preview is not stored (``preview_id`` is None).
    """
    settings = display_settings(session)
    options = ReaderOptions(date_format=settings.date_format, currency=settings.currency)
    _purge_expired(session, clock)

    files: list[PreviewFile] = []
    for upload in uploads:
        if len(files) >= MAX_UPLOAD_FILES:
            raise TooManyFilesError
        files.append(_read_one(session, extractor, upload, options))
    if not files:
        raise NoFilesError

    readable = [file for file in files if not file.unreadable]
    preview_id: str | None = None
    if readable:
        now = clock.now()
        preview_id = secrets.token_urlsafe(_PREVIEW_ID_BYTES)
        session.add(
            PendingImport(
                id=preview_id,
                created_at=now,
                expires_at=now + timedelta(minutes=PENDING_IMPORT_MINUTES),
                payload=_encode(files),
            )
        )
    session.commit()
    view = PreviewView(preview_id=preview_id, files=_classify(session, files))
    logger.info(
        "Import preview created: %d files, %d readable, %d transactions, %d duplicates",
        len(files),
        len(readable),
        view.to_import_count,
        view.duplicate_count,
    )
    return view


# -- the stored preview -------------------------------------------------------------------------


def _encode(files: list[PreviewFile]) -> dict[str, object]:
    return {
        "files": [
            {
                "name": file.name,
                "unreadable": file.unreadable,
                "period": [d.isoformat() for d in file.period] if file.period else None,
                "interpretation": (
                    {
                        "date_column": file.interpretation.date_column,
                        "two_dates_seen": file.interpretation.two_dates_seen,
                        "balance_column_found": file.interpretation.balance_column_found,
                        "credit_notations": list(file.interpretation.credit_notations),
                    }
                    if file.interpretation
                    else None
                ),
                "transactions": [
                    {
                        "date": row.date.isoformat(),
                        "description": row.description,
                        "amount_minor": row.amount_minor,
                        "type": str(row.type),
                        "merchant": row.merchant,
                    }
                    for row in file.rows
                ],
                "unreadable_lines": [
                    {"page": line.page, "text": line.text} for line in file.unreadable_lines
                ],
                **_encode_held(file.held),
            }
            for file in files
        ]
    }


def _encode_override(override: LayoutOverride) -> dict[str, object]:
    return {
        "date_choice": str(override.date_choice) if override.date_choice else None,
        "has_balance_column": override.has_balance_column,
    }


def _decode_override(raw: dict[str, Any] | None) -> LayoutOverride:
    if not raw:
        return LayoutOverride()
    choice = raw.get("date_choice")
    return LayoutOverride(
        date_choice=DateChoice(choice) if choice else None,
        has_balance_column=raw.get("has_balance_column"),
    )


def _encode_held(held: HeldReading | None) -> dict[str, object]:
    if held is None:
        return {}
    return {
        "lines": [{"number": number, "lines": list(lines)} for number, lines in held.pages],
        "signature": held.signature,
        "totals": {
            "purchases_minor": held.totals.purchases_minor,
            "credits_minor": held.totals.credits_minor,
        },
        "override": _encode_override(held.override),
        "corrections": _encode_override(held.corrections),
    }


def _decode_held(raw: dict[str, Any]) -> HeldReading | None:
    """The held reading, or None for a file stored without lines (it cannot be corrected)."""
    pages = raw.get("lines")
    if pages is None:
        return None
    totals = raw.get("totals") or {}
    return HeldReading(
        pages=tuple((page["number"], tuple(page["lines"])) for page in pages),
        signature=raw.get("signature"),
        totals=StatementTotals(
            purchases_minor=totals.get("purchases_minor"),
            credits_minor=totals.get("credits_minor"),
        ),
        override=_decode_override(raw.get("override")),
        corrections=_decode_override(raw.get("corrections")),
    )


def _decode(payload: dict[str, object]) -> list[PreviewFile]:
    decoded: list[PreviewFile] = []
    for raw in cast("list[dict[str, Any]]", payload["files"]):  # JSON we wrote ourselves
        period = raw["period"]
        interpretation = raw["interpretation"]
        held = _decode_held(raw)
        rows = [
            PreviewRow(
                date=dt.date.fromisoformat(row["date"]),
                description=row["description"],
                amount_minor=row["amount_minor"],
                type=TransactionType(row["type"]),
                merchant=row["merchant"],
            )
            for row in raw["transactions"]
        ]
        decoded.append(
            PreviewFile(
                name=raw["name"],
                unreadable=raw["unreadable"],
                period=(
                    (dt.date.fromisoformat(period[0]), dt.date.fromisoformat(period[1]))
                    if period
                    else None
                ),
                interpretation=(
                    PreviewInterpretation(
                        date_column=interpretation["date_column"],
                        two_dates_seen=interpretation["two_dates_seen"],
                        balance_column_found=interpretation["balance_column_found"],
                        credit_notations=tuple(interpretation["credit_notations"]),
                    )
                    if interpretation
                    else None
                ),
                rows=rows,
                unreadable_lines=[
                    PreviewLine(line["page"], line["text"]) for line in raw["unreadable_lines"]
                ],
                warnings=_warnings(held.totals, rows) if held else [],
                held=held,
            )
        )
    return decoded


def _live_pending(session: Session, clock: Clock, preview_id: str) -> PendingImport:
    """The pending import, or ``PreviewExpiredError`` (an expired row is deleted on the way)."""
    pending = session.get(PendingImport, preview_id)
    if pending is None:
        raise PreviewExpiredError
    if pending.expires_at <= clock.now():
        session.delete(pending)
        session.commit()
        raise PreviewExpiredError
    return pending


def get_preview(session: Session, clock: Clock, preview_id: str) -> PreviewView:
    pending = _live_pending(session, clock, preview_id)
    files = [
        replace(file, layout_stored=True) if _has_stored_layout(session, file) else file
        for file in _decode(pending.payload)
    ]
    return PreviewView(preview_id=pending.id, files=_classify(session, files))


def _has_stored_layout(session: Session, file: PreviewFile) -> bool:
    if file.unreadable or file.held is None or not file.held.signature:
        return False
    return layout_store.find_by_signature(session, file.held.signature) is not None


CORRECTIONS = ("swap_date", "no_balance")


def correct_file(
    session: Session, clock: Clock, preview_id: str, file_index: int, correction: str
) -> None:
    """Read one held file again with the user's correction, without the PDF.

    ``correction`` is ``swap_date`` (use the other date column) or ``no_balance``. Only this
    file changes and the preview keeps its expiry. Raises ``PreviewExpiredError`` for an unknown
    or expired preview and ``LookupError`` for a bad index or correction, an unreadable file or
    one held without lines. Raises ``CorrectionNotApplicableError`` when the statement has no
    second date (``swap_date``) or no balance column (``no_balance``) and ``EmptyRereadError``
    when the change would leave no transactions; on either nothing is changed.
    """
    pending = _live_pending(session, clock, preview_id)
    files = _decode(pending.payload)
    if correction not in CORRECTIONS:
        raise LookupError
    file, held = _correctable(files, file_index)
    reading = file.interpretation
    if reading is None:
        raise LookupError
    applies = reading.two_dates_seen if correction == "swap_date" else reading.balance_column_found
    if not applies:
        raise CorrectionNotApplicableError

    override, corrections = held.override, held.corrections
    if correction == "swap_date":
        other = DateChoice.EARLIER if reading.date_column == DateChoice.LATER else DateChoice.LATER
        override = replace(override, date_choice=other)
        corrections = replace(corrections, date_choice=other)
    else:
        override = replace(override, has_balance_column=False)
        corrections = replace(corrections, has_balance_column=False)

    _reread(session, pending, files, file_index, override, corrections)
    session.commit()
    logger.info("Import preview corrected: %s", correction)


def _correctable(files: list[PreviewFile], file_index: int) -> tuple[PreviewFile, HeldReading]:
    """The file and its held lines, or ``LookupError`` for a bad index, an unreadable file or
    one held without lines."""
    if not 0 <= file_index < len(files):
        raise LookupError
    file = files[file_index]
    if file.unreadable or file.held is None:
        raise LookupError
    return file, file.held


def _reread(
    session: Session,
    pending: PendingImport,
    files: list[PreviewFile],
    file_index: int,
    override: LayoutOverride,
    corrections: LayoutOverride,
) -> None:
    """Read one held file again and store it in the pending import (no commit).

    A re-read that finds no transactions raises ``EmptyRereadError`` and stores nothing.
    """
    file, held = _correctable(files, file_index)
    settings = display_settings(session)
    options = ReaderOptions(date_format=settings.date_format, currency=settings.currency)
    document = ExtractedDocument(
        pages=[ExtractedPage(number, list(lines)) for number, lines in held.pages]
    )
    reread = _read_document(file.name, document, held.signature, override, corrections, options)
    if reread.unreadable:
        raise EmptyRereadError
    files[file_index] = reread
    pending.payload = _encode(files)


def clear_layout(session: Session, clock: Clock, preview_id: str, file_index: int) -> None:
    """Forget the stored layout for a file's header row and read the file again without it.

    The file is re-read with no override and no corrections, so what the user corrected before
    (or on this preview) no longer applies and is not stored on confirm. Only this file changes.
    Raises ``PreviewExpiredError``, ``LookupError`` (bad index, unreadable file or one held
    without lines) or ``EmptyRereadError``; on any of them nothing is changed.
    """
    pending = _live_pending(session, clock, preview_id)
    files = _decode(pending.payload)
    _, held = _correctable(files, file_index)
    _reread(session, pending, files, file_index, LayoutOverride(), LayoutOverride())
    if held.signature:
        layout_store.delete_by_signature(session, held.signature)
    session.commit()
    logger.info("Statement layout cleared")


def cancel_import(session: Session, preview_id: str) -> None:
    _delete_pending(session, PendingImport.id == preview_id)
    session.commit()
    logger.info("Import cancelled")


def confirm_import(session: Session, clock: Clock, preview_id: str) -> int:
    """Save every readable file's rows as one import; returns the new batch's id.

    Raises ``PreviewExpiredError`` for an unknown, expired or already confirmed preview and
    ``NothingToImportError`` when it holds no rows. One commit, so it is all or nothing.
    """
    pending = _live_pending(session, clock, preview_id)
    files = [file for file in _classify(session, _decode(pending.payload)) if not file.unreadable]
    rows = [row for file in files for row in file.rows]
    duplicate_count = sum(len(file.duplicates) for file in files)
    if not rows:
        raise NothingToImportError
    if _delete_pending(session, PendingImport.id == preview_id) != 1:
        raise PreviewExpiredError  # someone confirmed it a moment ago

    periods = [file.period for file in files if file.period]
    batch = ImportBatch(
        created_at=clock.now(),
        file_names=[file.name for file in files],
        period_start=min((start for start, _ in periods), default=None),
        period_end=max((end for _, end in periods), default=None),
        imported_count=len(rows),
        duplicate_count=duplicate_count,
    )
    session.add(batch)
    session.flush()
    session.execute(
        insert(Transaction),
        [
            {
                "original_date": row.date,
                "original_amount_minor": row.amount_minor,
                "original_description": row.description,
                "original_type": str(row.type),
                "date": row.date,
                "amount_minor": row.amount_minor,
                "type": str(row.type),
                "merchant": row.merchant,
                "category_id": _tag(row).id,
                "note": None,
                "edited": False,
                "categorised_by": str(row.categorised_by),
                "reviewed": False,
                "import_batch_id": batch.id,
            }
            for row in rows
        ],
    )
    for file in files:
        held = file.held
        if held and held.signature and held.corrections != LayoutOverride():
            layout_store.upsert(
                session,
                held.signature,
                str(held.corrections.date_choice) if held.corrections.date_choice else None,
                held.corrections.has_balance_column,
            )
    flagged = review.flag_batch(session, clock, batch.id)
    session.commit()
    logger.info(
        "Import confirmed: batch %d, %d transactions, %d duplicates skipped, %d flagged",
        batch.id,
        len(rows),
        duplicate_count,
        flagged,
    )
    return batch.id


# -- looking back -------------------------------------------------------------------------------


def get_import_summary(session: Session, batch_id: int) -> ImportSummary | None:
    batch = session.get(ImportBatch, batch_id)
    if batch is None:
        return None
    months = [
        MonthSpend(year_month, spend)
        for year_month, spend in transaction_queries.spend_by_month_for_batch(session, batch_id)
    ]
    return ImportSummary(
        batch_id=batch.id,
        imported_count=batch.imported_count,
        file_names=list(batch.file_names),
        spend_minor=sum(month.spend_minor for month in months),
        months=months,
        repayments_minor=transaction_queries.repayments_for_batch(session, batch_id),
    )


def recent_imports(session: Session, limit: int = 5) -> list[RecentImport]:
    newest_first = select(ImportBatch).order_by(
        ImportBatch.created_at.desc(), ImportBatch.id.desc()
    )
    batches = session.scalars(newest_first.limit(limit))
    return [
        RecentImport(
            batch_id=batch.id,
            imported_on=batch.created_at.date(),
            statement_count=len(batch.file_names),
            period=(
                (batch.period_start, batch.period_end)
                if batch.period_start and batch.period_end
                else None
            ),
            imported_count=batch.imported_count,
        )
        for batch in batches
    ]


def _period(batch: ImportBatch) -> tuple[dt.date, dt.date] | None:
    if batch.period_start and batch.period_end:
        return (batch.period_start, batch.period_end)
    return None


def import_history(session: Session) -> list[ImportHistoryItem]:
    """Every import, newest first. Read only; the counts are the saved ones, never recounted."""
    batches = session.scalars(
        select(ImportBatch).order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
    )
    return [
        ImportHistoryItem(
            batch_id=batch.id,
            created_at=batch.created_at,
            file_names=tuple(batch.file_names),
            period=_period(batch),
            imported_count=batch.imported_count,
            duplicate_count=batch.duplicate_count,
        )
        for batch in batches
    ]


def get_delete_import_prompt(session: Session, batch_id: int) -> DeleteImportPrompt:
    """The question for deleting an import. Raises ``ImportNotFoundError`` for an unknown id."""
    batch = session.get(ImportBatch, batch_id)
    if batch is None:
        raise ImportNotFoundError
    return DeleteImportPrompt(
        batch_id=batch.id,
        created_at=batch.created_at,
        file_names=tuple(batch.file_names),
        transaction_count=transaction_queries.count_for_batch(session, batch_id),
    )


def delete_import(session: Session, batch_id: int) -> int:
    """Delete an import and, through the database cascade, every transaction in it.

    Learned rules, merchant aliases, categories and statement layouts have no link to an import,
    so they stay. Returns how many transactions went; raises ``ImportNotFoundError`` for an unknown
    id. One commit.
    """
    count = transaction_queries.count_for_batch(session, batch_id)
    result = cast(
        "CursorResult[Any]", session.execute(delete(ImportBatch).where(ImportBatch.id == batch_id))
    )
    if result.rowcount == 0:
        raise ImportNotFoundError
    session.commit()
    logger.info("Import deleted: batch %d, %d transactions", batch_id, count)
    return count
