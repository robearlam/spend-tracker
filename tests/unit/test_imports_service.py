"""The import service against a real migrated SQLite database, with the shared fakes."""

import json
import logging
from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from spend_tracker.db.models import (
    Category,
    ImportBatch,
    PendingImport,
    StatementLayout,
    Transaction,
)
from spend_tracker.domain.errors import (
    CorrectionNotApplicableError,
    EmptyRereadError,
    NoFilesError,
    NotAPdfError,
    NothingToImportError,
    PreviewExpiredError,
    TooManyFilesError,
    UnreadablePdfError,
)
from spend_tracker.domain.statement_reader.models import ExtractedPage, LayoutOverride
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.services import auth, imports, rules
from spend_tracker.services.imports import StatementUpload
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.fakes.pdf import FakePdfExtractor
from tests.support import statements
from tests.support.starter import starter

GROCER = f"{starter('groceries').keyword} 1234 SYDNEY"  # shipped starter rules' merchants
SUB_MERCHANT = f"{starter('subscriptions').keyword}.COM"

PDF = b"%PDF-1.7 fake"
PERIOD = "Statement period  01 Nov 2026 to 30 Nov 2026"
NOVEMBER = [
    "2026-10-30  SQ *EXAMPLE PROVIDORE HILLTON  84.25",
    "2026-11-02  EXAMPLE FRESHWAY 3021  15.10",
    "2026-11-03  EXAMPLE ONLINE MARKETPLACE  -15.00",
    "2026-11-10  PAYMENT - THANK YOU  -500.00",
]
DECEMBER = ["2026-12-05  EXAMPLE CAFE HILLTON  5.50"]


def _pages(*lines: str) -> list[ExtractedPage]:
    return [ExtractedPage(1, [statements.LAYOUT_C_HEADER, *lines])]


def _upload(name: str = "november.pdf", content: bytes = PDF) -> StatementUpload:
    return StatementUpload(name, content)


@pytest.fixture
def account(db_session: Session) -> None:
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )


def _count(
    session: Session, model: type[PendingImport] | type[Transaction] | type[StatementLayout]
) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def _preview(
    session: Session,
    clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    *uploads: StatementUpload,
) -> imports.PreviewView:
    return imports.preview_import(session, clock, fake_pdf, uploads)


@pytest.mark.usefixtures("account")
def test_a_preview_reads_the_rows_and_stores_nothing_in_transactions(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(PERIOD, *NOVEMBER)

    view = _preview(db_session, fake_clock, fake_pdf, _upload())

    assert view.preview_id is not None
    assert view.to_import_count == 4
    assert view.purchases_minor == 8425 + 1510
    assert (view.refund_count, view.repayment_count) == (1, 1)
    [file] = view.files
    assert not file.unreadable
    assert file.period == (date(2026, 11, 1), date(2026, 11, 30))
    assert [(r.date, r.type, r.amount_minor) for r in file.rows] == [
        (date(2026, 10, 30), TransactionType.PURCHASE, 8425),
        (date(2026, 11, 2), TransactionType.PURCHASE, 1510),
        (date(2026, 11, 3), TransactionType.REFUND, 1500),
        (date(2026, 11, 10), TransactionType.REPAYMENT, 50000),
    ]
    assert [r.merchant for r in file.rows][:2] == ["EXAMPLE PROVIDORE", "EXAMPLE FRESHWAY"]
    assert _count(db_session, Transaction) == 0
    assert _count(db_session, PendingImport) == 1


@pytest.mark.usefixtures("account")
def test_the_stored_preview_holds_parsed_rows_and_no_pdf_bytes(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    _preview(db_session, fake_clock, fake_pdf, _upload(content=PDF + b"SECRET-BYTES"))

    stored = json.dumps(db_session.scalars(select(PendingImport)).one().payload)

    assert "SECRET-BYTES" not in stored
    assert "%PDF" not in stored
    assert "EXAMPLE PROVIDORE" in stored


@pytest.mark.usefixtures("account")
def test_the_preview_round_trips_through_the_stored_payload(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(PERIOD, *NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None

    assert imports.get_preview(db_session, fake_clock, view.preview_id) == view


@pytest.mark.usefixtures("account")
def test_an_unreadable_file_alone_stores_no_preview(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.fail_with = UnreadablePdfError()

    view = _preview(db_session, fake_clock, fake_pdf, _upload("scan.pdf"))

    assert view.preview_id is None
    assert [(f.name, f.unreadable) for f in view.files] == [("scan.pdf", True)]
    assert _count(db_session, PendingImport) == 0


@pytest.mark.usefixtures("account")
def test_a_pdf_with_no_transaction_lines_is_unreadable(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages("Page 1 of 1", "Interest is charged on the closing balance.")

    view = _preview(db_session, fake_clock, fake_pdf, _upload())

    assert view.preview_id is None
    assert view.files[0].unreadable


@pytest.mark.usefixtures("account")
def test_one_unreadable_file_does_not_stop_the_others(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {"december.pdf": _pages(*DECEMBER)}

    view = _preview(db_session, fake_clock, fake_pdf, _upload("scan.pdf"), _upload("december.pdf"))

    assert view.preview_id is not None
    assert [(f.name, f.unreadable) for f in view.files] == [
        ("scan.pdf", True),
        ("december.pdf", False),
    ]
    assert [f.name for f in view.readable_files] == ["december.pdf"]
    assert view.to_import_count == 1


@pytest.mark.usefixtures("account")
def test_unreadable_lines_and_interpretation_are_reported(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*DECEMBER, "2026-12-06  EXAMPLE SHOP with no amount")

    view = _preview(db_session, fake_clock, fake_pdf, _upload("december.pdf"))

    [file] = view.files
    assert [(line.page, line.text) for line in file.unreadable_lines] == [
        (1, "2026-12-06 EXAMPLE SHOP with no amount")
    ]
    assert view.unreadable_line_count == 1
    assert file.interpretation is not None
    assert file.interpretation.date_column == "earlier"
    assert not file.interpretation.balance_column_found


@pytest.mark.usefixtures("account")
def test_a_file_without_a_pdf_header_refuses_the_whole_upload(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)

    with pytest.raises(NotAPdfError) as caught:
        _preview(db_session, fake_clock, fake_pdf, _upload("a.pdf"), _upload("b.pdf", b"hello"))

    assert caught.value.message == "b.pdf isn't a PDF"
    assert _count(db_session, PendingImport) == 0


@pytest.mark.usefixtures("account")
def test_more_than_24_files_are_refused_and_nothing_is_stored(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*DECEMBER)
    uploads = [_upload(f"{n}.pdf") for n in range(25)]

    with pytest.raises(TooManyFilesError) as caught:
        _preview(db_session, fake_clock, fake_pdf, *uploads)

    assert caught.value.message == "You can upload up to 24 files at a time"
    assert _count(db_session, PendingImport) == 0
    assert len(fake_pdf.calls) == 24


@pytest.mark.usefixtures("account")
def test_exactly_24_files_are_accepted(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*DECEMBER)

    view = _preview(db_session, fake_clock, fake_pdf, *[_upload(f"{n}.pdf") for n in range(24)])

    assert len(view.files) == 24


@pytest.mark.usefixtures("account")
def test_no_files_is_refused(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    with pytest.raises(NoFilesError) as caught:
        _preview(db_session, fake_clock, fake_pdf)
    assert caught.value.message == "Choose at least one PDF"


@pytest.mark.usefixtures("account")
def test_uploads_are_consumed_one_at_a_time(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*DECEMBER)
    extracted_before_each: list[int] = []

    def uploads() -> Iterator[StatementUpload]:
        for n in range(3):
            extracted_before_each.append(len(fake_pdf.calls))
            yield _upload(f"{n}.pdf")

    imports.preview_import(db_session, fake_clock, fake_pdf, uploads())

    assert extracted_before_each == [0, 1, 2]  # file n is read before file n+1 is asked for


@pytest.mark.usefixtures("account")
def test_an_upload_purges_expired_previews_but_keeps_live_ones(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*DECEMBER)
    old = _preview(db_session, fake_clock, fake_pdf, _upload("old.pdf"))
    fake_clock.advance(timedelta(minutes=30))
    live = _preview(db_session, fake_clock, fake_pdf, _upload("live.pdf"))
    fake_clock.advance(timedelta(minutes=31))  # old is 61 minutes old, live is 31

    _preview(db_session, fake_clock, fake_pdf, _upload("new.pdf"))

    ids = set(db_session.scalars(select(PendingImport.id)))
    assert old.preview_id not in ids
    assert live.preview_id in ids
    assert len(ids) == 2


@pytest.mark.usefixtures("account")
def test_confirm_saves_every_readable_file_as_one_import(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {
        "november.pdf": _pages(PERIOD, *NOVEMBER),
        "december.pdf": _pages("Statement period  01 Dec 2026 to 31 Dec 2026", *DECEMBER),
    }
    view = _preview(
        db_session,
        fake_clock,
        fake_pdf,
        _upload("november.pdf"),
        _upload("december.pdf"),
        _upload("scan.pdf"),
    )
    assert view.preview_id is not None

    batch_id = imports.confirm_import(db_session, fake_clock, view.preview_id)

    batch = db_session.get(ImportBatch, batch_id)
    assert batch is not None
    assert batch.file_names == ["november.pdf", "december.pdf"]
    assert (batch.period_start, batch.period_end) == (date(2026, 11, 1), date(2026, 12, 31))
    assert (batch.imported_count, batch.duplicate_count) == (5, 0)
    assert db_session.scalar(select(func.count()).select_from(ImportBatch)) == 1
    assert _count(db_session, Transaction) == 5
    assert _count(db_session, PendingImport) == 0


@pytest.mark.usefixtures("account")
def test_confirmed_rows_have_original_equal_effective_and_category_other(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    imports.confirm_import(db_session, fake_clock, view.preview_id)

    other = db_session.scalars(select(Category).where(Category.is_other)).one()
    rows = db_session.scalars(select(Transaction).order_by(Transaction.id)).all()
    assert len(rows) == 4
    for row in rows:
        assert (row.original_date, row.original_amount_minor, row.original_type) == (
            row.date,
            row.amount_minor,
            row.type,
        )
        assert row.original_description
        assert row.category_id == other.id
        assert (row.categorised_by, row.edited, row.reviewed, row.note) == (
            "none",
            False,
            False,
            None,
        )
        assert isinstance(row.amount_minor, int)
        assert row.amount_minor > 0
    first = rows[0]
    assert (first.amount_minor, first.type, first.merchant) == (
        8425,
        "purchase",
        "EXAMPLE PROVIDORE",
    )
    assert first.original_description == "SQ *EXAMPLE PROVIDORE HILLTON"
    assert [r.type for r in rows] == ["purchase", "purchase", "refund", "repayment"]


@pytest.mark.usefixtures("account")
def test_confirming_twice_saves_nothing_more(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    imports.confirm_import(db_session, fake_clock, view.preview_id)

    with pytest.raises(PreviewExpiredError):
        imports.confirm_import(db_session, fake_clock, view.preview_id)

    assert _count(db_session, Transaction) == 4
    assert db_session.scalar(select(func.count()).select_from(ImportBatch)) == 1


@pytest.mark.usefixtures("account")
def test_confirming_an_unknown_preview_saves_nothing(
    db_session: Session, fake_clock: FakeClock
) -> None:
    with pytest.raises(PreviewExpiredError) as caught:
        imports.confirm_import(db_session, fake_clock, "no-such-preview")

    assert caught.value.message == "This preview has expired. Upload your statements again."
    assert _count(db_session, Transaction) == 0


@pytest.mark.usefixtures("account")
def test_confirming_after_an_hour_saves_nothing_and_removes_the_preview(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    fake_clock.advance(timedelta(minutes=60))

    with pytest.raises(PreviewExpiredError):
        imports.confirm_import(db_session, fake_clock, view.preview_id)

    assert _count(db_session, Transaction) == 0
    assert _count(db_session, PendingImport) == 0


@pytest.mark.usefixtures("account")
def test_a_preview_is_still_good_just_under_an_hour(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    fake_clock.advance(timedelta(minutes=59, seconds=59))

    assert imports.get_preview(db_session, fake_clock, view.preview_id) == view


@pytest.mark.usefixtures("account")
def test_a_preview_with_no_rows_cannot_be_confirmed(
    db_session: Session, fake_clock: FakeClock
) -> None:
    db_session.add(
        PendingImport(
            id="empty",
            created_at=fake_clock.now(),
            expires_at=fake_clock.now() + timedelta(minutes=5),
            payload={"files": []},
        )
    )
    db_session.commit()

    with pytest.raises(NothingToImportError):
        imports.confirm_import(db_session, fake_clock, "empty")


@pytest.mark.usefixtures("account")
def test_cancel_removes_the_preview_and_saves_nothing(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None

    imports.cancel_import(db_session, view.preview_id)
    imports.cancel_import(db_session, view.preview_id)  # cancelling twice is harmless

    assert _count(db_session, PendingImport) == 0
    assert _count(db_session, Transaction) == 0
    with pytest.raises(PreviewExpiredError):
        imports.get_preview(db_session, fake_clock, view.preview_id)


@pytest.mark.usefixtures("account")
def test_the_summary_adds_spend_by_calendar_month_and_leaves_repayments_out(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(PERIOD, *NOVEMBER)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    batch_id = imports.confirm_import(db_session, fake_clock, view.preview_id)

    summary = imports.get_import_summary(db_session, batch_id)

    assert summary is not None
    assert summary.imported_count == 4
    assert summary.file_names == ["november.pdf"]
    assert [(m.year_month, m.spend_minor) for m in summary.months] == [
        ("2026-10", 8425),
        ("2026-11", 1510 - 1500),
    ]
    assert summary.spend_minor == 8425 + 10
    assert summary.repayments_minor == 50000


@pytest.mark.usefixtures("account")
def test_an_unknown_import_has_no_summary(db_session: Session) -> None:
    assert imports.get_import_summary(db_session, 999) is None


@pytest.mark.usefixtures("account")
def test_recent_imports_lists_the_newest_first(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {
        "november.pdf": _pages(PERIOD, *NOVEMBER),
        "december.pdf": _pages(*DECEMBER),
    }
    for name in ("november.pdf", "december.pdf"):
        view = _preview(db_session, fake_clock, fake_pdf, _upload(name))
        assert view.preview_id is not None
        imports.confirm_import(db_session, fake_clock, view.preview_id)
        fake_clock.advance(timedelta(days=1))

    recent = imports.recent_imports(db_session)

    assert [(r.imported_count, r.statement_count, r.period) for r in recent] == [
        (1, 1, None),
        (4, 1, (date(2026, 11, 1), date(2026, 11, 30))),
    ]
    assert recent[1].imported_on == date(2026, 12, 1)
    assert imports.recent_imports(db_session, limit=1) == recent[:1]


A_LINES = [statements.LAYOUT_A_HEADER, *statements.LAYOUT_A_LINES]


@pytest.mark.usefixtures("account")
def test_a_payload_stored_without_the_held_keys_still_decodes(
    db_session: Session, fake_clock: FakeClock
) -> None:
    file = {
        "name": "old.pdf",
        "unreadable": False,
        "period": None,
        "interpretation": None,
        "transactions": [
            {
                "date": "2026-11-02",
                "description": "EXAMPLE CAFE",
                "amount_minor": 550,
                "type": "purchase",
                "merchant": "EXAMPLE CAFE",
            }
        ],
        "unreadable_lines": [],
    }
    db_session.add(
        PendingImport(
            id="old",
            created_at=fake_clock.now(),
            expires_at=fake_clock.now() + timedelta(minutes=5),
            payload={"files": [file]},
        )
    )
    db_session.commit()

    [decoded] = imports.get_preview(db_session, fake_clock, "old").files
    assert (decoded.held, decoded.warnings) == (None, [])
    with pytest.raises(LookupError):  # without held lines it cannot be corrected
        imports.correct_file(db_session, fake_clock, "old", 0, "swap_date")
    assert imports.confirm_import(db_session, fake_clock, "old")
    assert _count(db_session, StatementLayout) == 0


@pytest.mark.usefixtures("account")
def test_a_correction_reads_the_held_lines_again_and_never_asks_the_extractor(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    assert view.files[0].rows[0].date == date(2026, 11, 1)

    imports.correct_file(db_session, fake_clock, view.preview_id, 0, "swap_date")

    corrected = imports.get_preview(db_session, fake_clock, view.preview_id).files[0]
    assert corrected.rows[0].date == date(2026, 11, 3)
    assert fake_pdf.calls == ["november.pdf"]
    assert corrected.held is not None
    assert corrected.held.corrections.date_choice == "later"
    assert corrected.held.signature is not None


@pytest.mark.usefixtures("account")
@pytest.mark.parametrize(("index", "correction"), [(1, "swap_date"), (0, "other")])
def test_a_correction_with_a_bad_index_or_name_is_refused(
    db_session: Session,
    fake_clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    index: int,
    correction: str,
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None

    with pytest.raises(LookupError):
        imports.correct_file(db_session, fake_clock, view.preview_id, index, correction)


@pytest.mark.usefixtures("account")
def test_a_correction_after_expiry_says_the_preview_expired(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    fake_clock.advance(timedelta(minutes=61))

    with pytest.raises(PreviewExpiredError):
        imports.correct_file(db_session, fake_clock, view.preview_id, 0, "swap_date")


def _payload(session: Session, preview_id: str) -> str:
    """The stored payload as canonical JSON, read fresh from the database."""
    pending = session.get(PendingImport, preview_id)
    assert pending is not None
    session.refresh(pending)
    return json.dumps(pending.payload, sort_keys=True)


@pytest.mark.usefixtures("account")
def test_a_correction_that_would_leave_no_transactions_keeps_the_previous_reading(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, ["Total purchases  $192.60", *A_LINES])]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    assert view.files[0].warnings == []  # 2.00 + 55.35 + 13.00 + 38.00 + 84.25
    before = _payload(db_session, view.preview_id)
    expires = db_session.get(PendingImport, view.preview_id)
    assert expires is not None
    expiry = expires.expires_at

    # every two-amount line would be unreadable, so nothing would be left to import
    with pytest.raises(EmptyRereadError) as raised:
        imports.correct_file(db_session, fake_clock, view.preview_id, 0, "no_balance")

    assert raised.value.message == (
        "That change would leave no transactions, so the previous reading was kept"
    )
    assert _payload(db_session, view.preview_id) == before
    after = imports.get_preview(db_session, fake_clock, view.preview_id)
    assert not after.files[0].unreadable
    assert len(after.files[0].rows) == 7
    db_session.refresh(expires)
    assert expires.expires_at == expiry


@pytest.mark.usefixtures("account")
@pytest.mark.parametrize("correction", ["swap_date", "no_balance"])
def test_a_correction_that_does_not_apply_is_refused_and_changes_nothing(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor, correction: str
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)  # one date per line, no balance column
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    before = _payload(db_session, view.preview_id)

    with pytest.raises(CorrectionNotApplicableError) as raised:
        imports.correct_file(db_session, fake_clock, view.preview_id, 0, correction)

    assert raised.value.message == "That correction doesn't apply to this statement"
    assert _payload(db_session, view.preview_id) == before


@pytest.mark.usefixtures("account")
def test_no_balance_applies_once_and_is_then_refused(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [
        ExtractedPage(
            1,
            [
                "Date  Description  Amount  Balance",
                "2026-11-01  EXAMPLE CAFE HILLTON  5.50  100.00",
                "2026-11-02  EXAMPLE FUEL NORTHTOWN  6.00  106.00",
                "2026-11-03  EXAMPLE BAKERY HILLTON  7.00",
            ],
        )
    ]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    assert view.files[0].interpretation is not None
    assert view.files[0].interpretation.balance_column_found

    imports.correct_file(db_session, fake_clock, view.preview_id, 0, "no_balance")

    corrected = imports.get_preview(db_session, fake_clock, view.preview_id).files[0]
    assert corrected.interpretation is not None
    assert not corrected.interpretation.balance_column_found
    with pytest.raises(CorrectionNotApplicableError):
        imports.correct_file(db_session, fake_clock, view.preview_id, 0, "no_balance")


@pytest.mark.usefixtures("account")
def test_layout_stored_shows_only_for_a_file_with_a_stored_layout(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    assert not imports.get_preview(db_session, fake_clock, first.preview_id).files[0].layout_stored
    imports.correct_file(db_session, fake_clock, first.preview_id, 0, "swap_date")
    imports.confirm_import(db_session, fake_clock, first.preview_id)

    second = _preview(db_session, fake_clock, fake_pdf, _upload("december.pdf"))
    assert second.preview_id is not None
    assert imports.get_preview(db_session, fake_clock, second.preview_id).files[0].layout_stored


@pytest.mark.usefixtures("account")
def test_clearing_a_layout_deletes_it_and_reads_the_file_without_it(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    imports.correct_file(db_session, fake_clock, first.preview_id, 0, "swap_date")
    imports.confirm_import(db_session, fake_clock, first.preview_id)
    fake_pdf.pages = [ExtractedPage(1, [line.replace("EXAMPLE", "SAMPLE") for line in A_LINES])]
    second = _preview(db_session, fake_clock, fake_pdf, _upload("december.pdf"))
    assert second.preview_id is not None
    assert second.files[0].rows[0].date == date(2026, 11, 3)  # the stored layout applies
    assert _count(db_session, StatementLayout) == 1

    imports.clear_layout(db_session, fake_clock, second.preview_id, 0)

    assert _count(db_session, StatementLayout) == 0
    cleared = imports.get_preview(db_session, fake_clock, second.preview_id).files[0]
    assert cleared.rows[0].date == date(2026, 11, 1)  # read as an unstored statement
    assert not cleared.layout_stored
    assert cleared.held is not None
    assert cleared.held.override == LayoutOverride()
    assert cleared.held.corrections == LayoutOverride()


@pytest.mark.usefixtures("account")
@pytest.mark.parametrize("index", [-1, 1])
def test_clearing_a_layout_with_a_bad_index_is_refused(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor, index: int
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None

    with pytest.raises(LookupError):
        imports.clear_layout(db_session, fake_clock, view.preview_id, index)


@pytest.mark.usefixtures("account")
def test_clearing_a_layout_after_expiry_says_the_preview_expired(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    fake_clock.advance(timedelta(minutes=61))

    with pytest.raises(PreviewExpiredError):
        imports.clear_layout(db_session, fake_clock, view.preview_id, 0)


@pytest.mark.usefixtures("account")
def test_confirm_stores_a_corrected_layout_once_and_the_next_upload_uses_it(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    imports.correct_file(db_session, fake_clock, first.preview_id, 0, "swap_date")
    imports.confirm_import(db_session, fake_clock, first.preview_id)

    [layout] = db_session.scalars(select(StatementLayout)).all()
    assert (layout.date_choice, layout.has_balance_column) == ("later", None)

    fake_pdf.pages = [ExtractedPage(1, [line.replace("EXAMPLE", "SAMPLE") for line in A_LINES])]
    second = _preview(db_session, fake_clock, fake_pdf, _upload("december.pdf"))
    assert second.files[0].rows[0].date == date(2026, 11, 3)
    assert second.files[0].held is not None
    assert second.files[0].held.corrections.date_choice is None  # nothing new to store


@pytest.mark.usefixtures("account")
def test_the_import_path_logs_counts_only(
    db_session: Session,
    fake_clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_pdf.pages = _pages(*NOVEMBER)
    caplog.set_level(logging.DEBUG)

    view = _preview(db_session, fake_clock, fake_pdf, _upload("secret-name.pdf"))
    assert view.preview_id is not None
    imports.confirm_import(db_session, fake_clock, view.preview_id)

    text = caplog.text
    assert "Import preview created: 1 files, 1 readable, 4 transactions" in text
    assert "Import confirmed: batch 1, 4 transactions" in text
    for secret in ("secret-name", "PROVIDORE", "84.25", "8425", "%PDF"):
        assert secret not in text


CAFE = "2026-12-05  EXAMPLE CAFE HILLTON  5.50"


def _import_cafes(
    session: Session, clock: FakeClock, fake_pdf: FakePdfExtractor, count: int
) -> None:
    fake_pdf.pages = _pages(*[CAFE] * count)
    view = _preview(session, clock, fake_pdf, _upload())
    assert view.preview_id is not None
    imports.confirm_import(session, clock, view.preview_id)


@pytest.mark.usefixtures("account")
def test_a_second_preview_of_the_same_file_is_all_duplicates_and_cannot_be_confirmed(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(PERIOD, *NOVEMBER)
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    imports.confirm_import(db_session, fake_clock, first.preview_id)

    second = _preview(db_session, fake_clock, fake_pdf, _upload())

    assert second.to_import_count == 0
    assert second.duplicate_count == 4
    assert second.files[0].rows == []
    assert len(second.files[0].duplicates) == 4
    assert second.preview_id is not None
    with pytest.raises(NothingToImportError):
        imports.confirm_import(db_session, fake_clock, second.preview_id)
    assert _count(db_session, Transaction) == 4


@pytest.mark.usefixtures("account")
@pytest.mark.parametrize(
    ("stored", "uploaded", "imported", "skipped"),
    [(1, 2, 1, 1), (2, 1, 0, 1), (2, 2, 0, 2), (0, 2, 2, 0)],
)
def test_identical_rows_are_matched_by_count(
    db_session: Session,
    fake_clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    stored: int,
    uploaded: int,
    imported: int,
    skipped: int,
) -> None:
    if stored:
        _import_cafes(db_session, fake_clock, fake_pdf, stored)
    fake_pdf.pages = _pages(*[CAFE] * uploaded)

    view = _preview(db_session, fake_clock, fake_pdf, _upload())

    assert (view.to_import_count, view.duplicate_count) == (imported, skipped)


@pytest.mark.usefixtures("account")
def test_identical_rows_in_two_files_count_together(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(CAFE)
    both = _preview(db_session, fake_clock, fake_pdf, _upload("a.pdf"), _upload("b.pdf"))
    assert (both.to_import_count, both.duplicate_count) == (2, 0)  # nothing stored yet

    _import_cafes(db_session, fake_clock, fake_pdf, 1)
    again = _preview(db_session, fake_clock, fake_pdf, _upload("a.pdf"), _upload("b.pdf"))

    assert [(len(f.rows), len(f.duplicates)) for f in again.files] == [(0, 1), (1, 0)]


@pytest.mark.usefixtures("account")
def test_confirm_stores_both_counts_and_the_payload_keeps_every_row(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    _import_cafes(db_session, fake_clock, fake_pdf, 1)
    fake_pdf.pages = _pages(CAFE, CAFE, "2026-12-06  EXAMPLE CAFE HILLTON  6.50")
    view = _preview(db_session, fake_clock, fake_pdf, _upload("december.pdf"))
    assert view.preview_id is not None
    pending = db_session.get(PendingImport, view.preview_id)
    assert pending is not None
    assert len(pending.payload["files"][0]["transactions"]) == 3  # type: ignore[index]  # JSON

    batch_id = imports.confirm_import(db_session, fake_clock, view.preview_id)

    batch = db_session.get(ImportBatch, batch_id)
    assert batch is not None
    assert (batch.imported_count, batch.duplicate_count) == (2, 1)
    assert _count(db_session, Transaction) == 3


@pytest.mark.usefixtures("account")
def test_corrections_still_work_on_a_preview_that_has_duplicates(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [ExtractedPage(1, A_LINES)]
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    imports.confirm_import(db_session, fake_clock, first.preview_id)
    second = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert second.preview_id is not None
    assert second.to_import_count == 0

    imports.correct_file(db_session, fake_clock, second.preview_id, 0, "swap_date")

    view = imports.get_preview(db_session, fake_clock, second.preview_id)
    # later dates are new, except the one line whose two dates are the same
    assert (view.to_import_count, view.duplicate_count) == (6, 1)


@pytest.mark.usefixtures("account")
def test_a_totals_warning_counts_the_duplicate_rows_too(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages("Total purchases  $5.50", CAFE)
    first = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert first.preview_id is not None
    imports.confirm_import(db_session, fake_clock, first.preview_id)

    second = _preview(db_session, fake_clock, fake_pdf, _upload())

    assert second.to_import_count == 0
    assert second.files[0].warnings == []  # 5.50 extracted equals the printed 5.50


@pytest.mark.usefixtures("account")
def test_display_settings_come_from_the_account(db_session: Session) -> None:
    assert imports.display_settings(db_session) == imports.DisplaySettings("AUD", "DD/MM/YYYY")


# -- categorising on import ---------------------------------------------------------------------

CATEGORISED = [
    f"2026-11-02  {GROCER}  54.20",
    f"2026-11-03  {SUB_MERCHANT}  16.99",
    "2026-11-04  EXAMPLE CAFE HILLTON  5.50",
    "2026-11-10  PAYMENT - THANK YOU  -500.00",
]


def _by_description(session: Session) -> dict[str, tuple[str, str]]:
    rows = session.execute(
        select(
            Transaction.original_description,
            Category.name,
            Transaction.categorised_by,
        ).join(Category, Category.id == Transaction.category_id)
    )
    return {description: (name, by) for description, name, by in rows}


@pytest.mark.usefixtures("account")
def test_the_preview_shows_each_rows_predicted_category(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*CATEGORISED)

    view = _preview(db_session, fake_clock, fake_pdf, _upload())

    [file] = view.files
    assert [(r.category.name if r.category else None, r.categorised_by) for r in file.rows] == [
        ("Groceries", "starter"),
        ("Subscriptions", "starter"),
        ("Other", "none"),
        ("Other", "none"),
    ]


@pytest.mark.usefixtures("account")
def test_confirmed_rows_carry_starter_and_none_categories(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*CATEGORISED)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None

    imports.confirm_import(db_session, fake_clock, view.preview_id)

    assert _by_description(db_session) == {
        GROCER: ("Groceries", "starter"),
        SUB_MERCHANT: ("Subscriptions", "starter"),
        "EXAMPLE CAFE HILLTON": ("Other", "none"),
        "PAYMENT - THANK YOU": ("Other", "none"),
    }


@pytest.mark.usefixtures("account")
def test_a_rule_learned_between_preview_and_confirm_applies(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*CATEGORISED)
    view = _preview(db_session, fake_clock, fake_pdf, _upload())
    assert view.preview_id is not None
    fun = db_session.scalars(select(Category).where(Category.name == "Fun & Entertainment")).one()
    rules.learn_rule(db_session, fake_clock, merchant=SUB_MERCHANT, keyword="", category_id=fun.id)
    db_session.commit()

    refreshed = imports.get_preview(db_session, fake_clock, view.preview_id)
    imports.confirm_import(db_session, fake_clock, view.preview_id)

    names = [r.category.name for r in refreshed.files[0].rows if r.category]
    assert names[1] == "Fun & Entertainment"
    assert _by_description(db_session)[SUB_MERCHANT] == ("Fun & Entertainment", "learned")
