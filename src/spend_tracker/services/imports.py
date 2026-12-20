"""Import use cases: read uploaded statements into a preview, then confirm, cancel or look back.

Nothing is saved to ``transaction`` before ``confirm_import``. PDF bytes are parsed in memory,
one file at a time, and dropped; only parsed rows wait in ``pending_import`` (ADR-004).
"""

import datetime as dt
import logging
import secrets
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, delete, insert, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, Category, ImportBatch, PendingImport, Transaction
from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.errors import (
    NoFilesError,
    NotAPdfError,
    NothingToImportError,
    PreviewExpiredError,
    TooManyFilesError,
    UnreadablePdfError,
)
from spend_tracker.domain.merchant import normalise_merchant
from spend_tracker.domain.statement_reader import (
    ReaderOptions,
    StatementReadResult,
    read_statement,
)
from spend_tracker.domain.thresholds import MAX_UPLOAD_FILES, PENDING_IMPORT_MINUTES
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services.ports import Clock, PdfExtractor

logger = logging.getLogger(__name__)

PDF_HEADER = b"%PDF-"
CATEGORISED_BY_NONE = "none"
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
class PreviewRow:
    date: dt.date
    description: str
    amount_minor: int
    type: TransactionType
    merchant: str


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
class PreviewFile:
    name: str
    unreadable: bool
    period: tuple[dt.date, dt.date] | None = None
    interpretation: PreviewInterpretation | None = None
    rows: list[PreviewRow] = field(default_factory=list)
    unreadable_lines: list[PreviewLine] = field(default_factory=list)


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
class CategoryTag:
    """A category as a tag shows it: its name and the palette index of its colour."""

    name: str
    colour_index: int


def display_settings(session: Session) -> DisplaySettings:
    """The account's currency and date format (the account exists: pages are behind login)."""
    account = session.scalars(select(Account).limit(1)).one()
    return DisplaySettings(currency=account.currency, date_format=account.date_format)


def import_category(session: Session) -> CategoryTag:
    """The category every imported transaction starts in: the one marked ``is_other``."""
    other = session.scalars(select(Category).where(Category.is_other)).one()
    return CategoryTag(name=other.name, colour_index=other.colour_index)


# -- reading uploads ----------------------------------------------------------------------------


def _read_one(
    extractor: PdfExtractor, upload: StatementUpload, options: ReaderOptions
) -> PreviewFile:
    if not upload.content.startswith(PDF_HEADER):
        raise NotAPdfError(upload.name)
    try:
        document = extractor.extract(upload.name, upload.content)
    except UnreadablePdfError:
        return PreviewFile(name=upload.name, unreadable=True)
    result = read_statement(document, options)
    if not result.transactions:
        return PreviewFile(name=upload.name, unreadable=True)
    return _file_from_result(upload.name, result)


def _file_from_result(name: str, result: StatementReadResult) -> PreviewFile:
    interpretation = result.interpretation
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
        rows=[
            PreviewRow(
                date=t.date,
                description=t.description,
                amount_minor=t.amount_minor,
                type=t.type,
                merchant=normalise_merchant(t.description),
            )
            for t in result.transactions
        ],
        unreadable_lines=[PreviewLine(line.page_number, line.text) for line in result.unreadable],
    )


def _delete_pending(session: Session, *conditions: ColumnElement[bool]) -> int:
    """Delete the pending imports matching ``conditions``; how many rows went."""
    result = cast("CursorResult[Any]", session.execute(delete(PendingImport).where(*conditions)))
    return result.rowcount


def _purge_expired(session: Session, clock: Clock) -> None:
    purged = _delete_pending(session, PendingImport.expires_at <= clock.now())
    if purged:
        logger.info("Purged %d expired previews", purged)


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
        files.append(_read_one(extractor, upload, options))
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
    view = PreviewView(preview_id=preview_id, files=files)
    logger.info(
        "Import preview created: %d files, %d readable, %d transactions",
        len(files),
        len(readable),
        view.to_import_count,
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
            }
            for file in files
        ]
    }


def _decode(payload: dict[str, object]) -> list[PreviewFile]:
    decoded: list[PreviewFile] = []
    for raw in cast("list[dict[str, Any]]", payload["files"]):  # JSON we wrote ourselves
        period = raw["period"]
        interpretation = raw["interpretation"]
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
                rows=[
                    PreviewRow(
                        date=dt.date.fromisoformat(row["date"]),
                        description=row["description"],
                        amount_minor=row["amount_minor"],
                        type=TransactionType(row["type"]),
                        merchant=row["merchant"],
                    )
                    for row in raw["transactions"]
                ],
                unreadable_lines=[
                    PreviewLine(line["page"], line["text"]) for line in raw["unreadable_lines"]
                ],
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
    return PreviewView(preview_id=pending.id, files=_decode(pending.payload))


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
    files = [file for file in _decode(pending.payload) if not file.unreadable]
    rows = [row for file in files for row in file.rows]
    if not rows:
        raise NothingToImportError
    if _delete_pending(session, PendingImport.id == preview_id) != 1:
        raise PreviewExpiredError  # someone confirmed it a moment ago

    other_id = session.scalars(select(Category.id).where(Category.is_other)).one()
    periods = [file.period for file in files if file.period]
    batch = ImportBatch(
        created_at=clock.now(),
        file_names=[file.name for file in files],
        period_start=min((start for start, _ in periods), default=None),
        period_end=max((end for _, end in periods), default=None),
        imported_count=len(rows),
        duplicate_count=0,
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
                "category_id": other_id,
                "note": None,
                "edited": False,
                "categorised_by": CATEGORISED_BY_NONE,
                "reviewed": False,
                "import_batch_id": batch.id,
            }
            for row in rows
        ],
    )
    session.commit()
    logger.info("Import confirmed: batch %d, %d transactions", batch.id, len(rows))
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
