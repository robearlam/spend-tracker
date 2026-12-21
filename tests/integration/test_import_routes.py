"""The import routes: upload, preview, confirm, cancel and done, through the real app."""

import logging
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import Response
from sqlalchemy import func, select

from spend_tracker.db.engine import SessionFactory
from spend_tracker.db.models import ImportBatch, PendingImport, StatementLayout, Transaction
from spend_tracker.domain.errors import UnreadablePdfError
from spend_tracker.domain.statement_reader.models import ExtractedPage
from spend_tracker.web import middleware
from tests.fakes.clock import FakeClock
from tests.fakes.pdf import FakePdfExtractor
from tests.support import statements
from tests.support.html import elements_with_testid, form_value, forms_by_action, visible_text
from tests.support.site import AppFactory, Site, read_preview

UNREADABLE = "Couldn't read any transactions from this PDF"
EXPIRED = "This preview has expired. Upload your statements again."
PDF = b"%PDF-1.7 fake"
MB = 1024 * 1024
LINES = [
    "2026-10-30  SQ *EXAMPLE PROVIDORE HILLTON  84.25",
    "2026-11-02  EXAMPLE FRESHWAY 3021  15.10",
    "2026-11-03  EXAMPLE ONLINE MARKETPLACE  -15.00",
    "2026-11-10  PAYMENT - THANK YOU  -500.00",
]


def _pages(*lines: str) -> list[ExtractedPage]:
    return [ExtractedPage(1, [statements.LAYOUT_C_HEADER, *lines])]


@pytest.fixture
def fake_site(
    app_factory: AppFactory, fake_clock: FakeClock, fake_pdf: FakePdfExtractor, tmp_path: Path
) -> Site:
    """A logged-in browser on an app that reads PDFs with the shared fake extractor."""
    client = app_factory(clock=fake_clock, pdf_extractor=fake_pdf)
    site = Site(client, app_factory, fake_clock, tmp_path / "data")
    site.start()
    return site


def _post_upload(
    site: Site, files: list[tuple[str, bytes]], *, token: str | None = None
) -> Response:
    if token is None:
        token = form_value(site.client.get("/import").text, "csrf_token")
    response: Response = site.client.post(
        "/import",
        data={"csrf_token": token},
        files=[("files", (name, content, "application/pdf")) for name, content in files],
        follow_redirects=False,
    )
    return response


def _session_factory(site: Site) -> SessionFactory:
    app = site.client.app
    assert isinstance(app, FastAPI)
    factory: SessionFactory = app.state.session_factory
    return factory


def _count(site: Site, model: type[PendingImport] | type[Transaction] | type[ImportBatch]) -> int:
    with _session_factory(site)() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def _preview_id(response: Response) -> str:
    location = response.headers["location"]
    assert location.startswith("/import/preview/")
    return location.removeprefix("/import/preview/")


def _confirm(site: Site, preview_id: str, *, token: str | None = None) -> Response:
    if token is None:
        token = form_value(site.client.get("/import").text, "csrf_token")
    response: Response = site.client.post(
        "/import/confirm",
        data={"csrf_token": token, "preview_id": preview_id},
        follow_redirects=False,
    )
    return response


# -- the upload page ------------------------------------------------------------------------------


def test_the_upload_page_shows_the_drop_zone_and_no_recent_imports_yet(fake_site: Site) -> None:
    response = fake_site.client.get("/import")

    assert response.status_code == 200
    text = visible_text(response.text)
    assert "Import statements" in text
    assert "Drop statement PDFs here, or choose files" in text
    assert "Read statements" in text
    assert "Recent imports" not in text
    assert 'enctype="multipart/form-data"' in response.text
    assert 'accept="application/pdf,.pdf"' in response.text


# -- validation --------------------------------------------------------------------------------


def test_a_non_pdf_with_a_pdf_name_is_refused(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    response = _post_upload(fake_site, [("statement.pdf", b"just some text")])

    assert response.status_code == 400
    assert "statement.pdf isn't a PDF" in visible_text(response.text)
    assert _count(fake_site, PendingImport) == 0


def test_a_pdf_header_is_what_counts_not_the_name(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*LINES)

    response = _post_upload(fake_site, [("statement.txt", PDF)])

    assert response.status_code == 303


def test_one_bad_file_refuses_the_whole_upload(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    fake_pdf.pages = _pages(*LINES)

    response = _post_upload(fake_site, [("good.pdf", PDF), ("bad.pdf", b"nope")])

    assert response.status_code == 400
    assert "bad.pdf isn't a PDF" in visible_text(response.text)
    assert _count(fake_site, PendingImport) == 0


def test_25_files_are_refused_and_24_are_accepted(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages("2026-11-02  EXAMPLE CAFE  5.50")

    too_many = _post_upload(fake_site, [(f"{n}.pdf", PDF) for n in range(25)])
    assert too_many.status_code == 400
    assert "You can upload up to 24 files at a time" in visible_text(too_many.text)
    assert _count(fake_site, PendingImport) == 0
    assert fake_pdf.calls == []

    allowed = _post_upload(fake_site, [(f"{n}.pdf", PDF) for n in range(24)])
    assert allowed.status_code == 303


def test_an_11_mb_file_is_refused_before_it_is_read(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*LINES)
    big = PDF + b"0" * (11 * MB)

    response = _post_upload(fake_site, [("big.pdf", big)])

    assert response.status_code == 400
    assert "big.pdf is larger than 10 MB" in visible_text(response.text)
    assert fake_pdf.calls == []
    assert _count(fake_site, PendingImport) == 0


def test_a_file_of_exactly_10_mb_is_accepted(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    fake_pdf.pages = _pages(*LINES)
    exactly = PDF + b"0" * (10 * MB - len(PDF))

    response = _post_upload(fake_site, [("large.pdf", exactly)])

    assert response.status_code == 303
    assert fake_pdf.calls == ["large.pdf"]


def test_one_byte_over_10_mb_is_refused(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    over = PDF + b"0" * (10 * MB - len(PDF) + 1)

    response = _post_upload(fake_site, [("large.pdf", over)])

    assert response.status_code == 400
    assert "large.pdf is larger than 10 MB" in visible_text(response.text)


@pytest.mark.parametrize("empty_part", [False, True])
def test_no_file_chosen_asks_for_one(fake_site: Site, empty_part: bool) -> None:
    token = form_value(fake_site.client.get("/import").text, "csrf_token")
    files = [("files", ("", b"", "application/octet-stream"))] if empty_part else None

    response = fake_site.client.post(
        "/import", data={"csrf_token": token}, files=files, follow_redirects=False
    )

    assert response.status_code == 400
    assert "Choose at least one PDF" in visible_text(response.text)


def test_a_folder_in_the_uploaded_name_is_dropped(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*LINES)

    response = _post_upload(fake_site, [("C:\\downloads\\statements\\november.pdf", PDF)])

    assert response.status_code == 303
    assert fake_pdf.calls == ["november.pdf"]


# -- unreadable files ----------------------------------------------------------------------------


def test_when_nothing_is_readable_the_upload_page_explains_and_stores_nothing(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.fail_with = UnreadablePdfError()

    response = _post_upload(fake_site, [("scanned-statement.pdf", PDF)])

    assert response.status_code == 200
    text = visible_text(response.text)
    assert UNREADABLE in text
    assert "scanned-statement.pdf" in text
    assert "Nothing was saved." in text
    assert "It may not be a credit card statement." in text
    assert "It may be a scanned image rather than a text PDF." in text
    assert 'role="alert"' in response.text
    assert _count(fake_site, PendingImport) == 0


def test_the_real_reader_refuses_an_image_only_and_a_text_free_pdf(
    site: Site, tmp_path: Path
) -> None:
    site.start()
    for path in (statements.image_only(tmp_path), statements.no_transactions(tmp_path)):
        preview = site.upload(path)
        assert UNREADABLE in preview.text
        assert preview.to_import == []
        assert preview.token == ""
    assert _count(site, PendingImport) == 0


def test_an_unreadable_file_shows_its_message_in_its_own_section_beside_a_readable_one(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {"november.pdf": _pages(*LINES)}  # scan.pdf has no pages

    response = _post_upload(fake_site, [("scan.pdf", PDF), ("november.pdf", PDF)])
    assert response.status_code == 303
    page = fake_site.client.get(response.headers["location"])

    sections = elements_with_testid(page.text, "file-section")
    assert [s.child_text("file-name") for s in sections] == ["scan.pdf", "november.pdf"]
    assert UNREADABLE in sections[0].text
    assert UNREADABLE not in sections[1].text
    assert "Import 4 transactions" in visible_text(page.text)
    assert "disabled" not in page.text.split("Import 4 transactions")[0].rsplit("<button", 1)[1]


# -- the preview page ---------------------------------------------------------------------------


def test_the_preview_shows_the_numbers_the_reading_and_the_rows(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [
        ExtractedPage(
            1,
            [
                "Statement period  01 Nov 2026 to 30 Nov 2026",
                statements.LAYOUT_A_HEADER,
                *statements.LAYOUT_A_LINES,
                "04/11/2026  03/11/2026  0000  EXAMPLE FEE with no amount",
            ],
        )
    ]
    response = _post_upload(fake_site, [("november.pdf", PDF)])
    page = fake_site.client.get(response.headers["location"])

    text = visible_text(page.text)
    assert "Check before importing" in text
    assert "Nothing has been saved yet." in text
    assert "7 to import" in text
    assert "1 line couldn't be read" in text
    assert "$192.60 purchases to import" in text
    assert "01/11/2026 \u2013 30/11/2026" in text
    assert "7 to import 1 unreadable" in text
    assert "Used the earlier date on each line (the transaction date)" in text
    assert "A balance column was found and ignored" in text
    assert "Credits marked with: CR" in text
    assert "Page 1 · 04/11/2026 03/11/2026 0000 EXAMPLE FEE with no amount" in text
    assert (
        "7 transactions from 1 statement · 1 refund · 1 repayment (not counted as spending)" in text
    )
    assert "Cancel" in text
    assert "Import 7 transactions" in text

    preview = read_preview(page.text)
    assert preview.unreadable == ["04/11/2026 03/11/2026 0000 EXAMPLE FEE with no amount"]
    assert preview.date_column == "Used the earlier date on each line (the transaction date)"
    first = preview.to_import[0]
    assert (first.description, first.merchant, first.amount, first.kind, first.category) == (
        "EXAMPLE CARAVAN PARK BRIGHTVALE",
        "EXAMPLE CARAVAN PARK BRIGHTVALE",
        "$2.00",
        "Purchase",
        "Other",
    )
    assert (first.iso_date, first.date) == ("2026-11-01", "01/11/2026")
    wine = preview.to_import[1]
    assert (wine.description, wine.merchant) == (
        "SQ *EXAMPLE WINE CELLARS BRIGHTVALE",
        "EXAMPLE WINE CELLARS",
    )
    assert [r.kind for r in preview.to_import[5:]] == ["Refund", "Repayment"]
    assert "$15.00 CR" in text
    assert "$1,000.00 CR" in text


def test_a_single_row_says_import_1_transaction(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages("2026-11-02  EXAMPLE CAFE  5.50")
    response = _post_upload(fake_site, [("one.pdf", PDF)])

    text = visible_text(fake_site.client.get(response.headers["location"]).text)

    assert "Import 1 transaction" in text
    assert "Import 1 transactions" not in text
    assert "1 transaction from 1 statement" in text
    assert "Each line has one date" in text
    assert "No balance column found" in text
    assert "No credits found" in text


def test_a_long_statement_folds_the_rest_of_its_rows_into_show_all(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*[f"2026-11-{day:02d}  EXAMPLE SHOP  {day}.00" for day in range(1, 13)])
    response = _post_upload(fake_site, [("long.pdf", PDF)])

    page = fake_site.client.get(response.headers["location"])

    assert "Show all 12" in visible_text(page.text)
    preview = read_preview(page.text)
    assert [row.iso_date for row in preview.to_import] == [f"2026-11-{d:02d}" for d in range(1, 13)]


def test_with_nothing_to_import_the_button_is_disabled(fake_site: Site) -> None:
    now = fake_site.clock.now()
    empty_file = {
        "name": "empty.pdf",
        "unreadable": False,
        "period": None,
        "interpretation": {
            "date_column": "earlier",
            "two_dates_seen": False,
            "balance_column_found": False,
            "credit_notations": [],
        },
        "transactions": [],
        "unreadable_lines": [],
    }
    with _session_factory(fake_site)() as session:
        session.add(
            PendingImport(
                id="empty-preview",
                created_at=now,
                expires_at=now + timedelta(minutes=5),
                payload={"files": [empty_file]},
            )
        )
        session.commit()

    page = fake_site.client.get("/import/preview/empty-preview")

    assert "Nothing to import" in visible_text(page.text)
    button = page.text.split("Nothing to import")[0].rsplit("<button", 1)[1]
    assert "disabled" in button
    assert "0 to import" in visible_text(page.text)
    # The file is shown collapsed: no unreadable section and nothing to list.
    section = elements_with_testid(page.text, "file-section")[0]
    assert "open" not in section.attrs


# -- confirm, cancel and the done page --------------------------------------------------------


def test_confirm_saves_the_rows_and_shows_what_was_added(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*LINES)
    preview_id = _preview_id(_post_upload(fake_site, [("november.pdf", PDF)]))

    response = _confirm(fake_site, preview_id)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/import/done/")
    done = fake_site.client.get(response.headers["location"])
    text = visible_text(done.text)
    assert "Imported 4 transactions" in text
    assert "From november.pdf" in text
    assert "$84.35 added to your spending" in text
    assert "October 2026 $84.25" in text
    assert "November 2026 $0.10" in text
    assert "Repayments (not counted) $500.00" in text
    assert "Go to dashboard" in text
    assert "Import more statements" in text
    assert (_count(fake_site, Transaction), _count(fake_site, ImportBatch)) == (4, 1)
    assert _count(fake_site, PendingImport) == 0


def test_the_upload_page_lists_the_import_afterwards(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages("Statement period  01 Nov 2026 to 30 Nov 2026", *LINES)
    _confirm(fake_site, _preview_id(_post_upload(fake_site, [("november.pdf", PDF)])))

    text = visible_text(fake_site.client.get("/import").text)

    assert "Recent imports" in text
    assert "01/12/2026 1 01/11/2026 \u2013 30/11/2026 4" in text


def test_confirming_twice_saves_nothing_more(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    fake_pdf.pages = _pages(*LINES)
    preview_id = _preview_id(_post_upload(fake_site, [("november.pdf", PDF)]))
    _confirm(fake_site, preview_id)

    second = _confirm(fake_site, preview_id)

    assert second.status_code == 400
    assert EXPIRED in visible_text(second.text)
    assert _count(fake_site, Transaction) == 4


def test_confirming_an_unknown_preview_says_so_and_saves_nothing(fake_site: Site) -> None:
    response = _confirm(fake_site, "not-a-real-preview")

    assert response.status_code == 400
    assert EXPIRED in visible_text(response.text)
    assert _count(fake_site, Transaction) == 0


def test_an_expired_preview_cannot_be_confirmed_or_viewed(
    fake_site: Site, fake_pdf: FakePdfExtractor, fake_clock: FakeClock
) -> None:
    fake_pdf.pages = _pages(*LINES)
    preview_id = _preview_id(_post_upload(fake_site, [("november.pdf", PDF)]))
    fake_clock.advance(timedelta(minutes=61))

    viewed = fake_site.client.get(f"/import/preview/{preview_id}")
    assert viewed.status_code == 404
    assert EXPIRED in visible_text(viewed.text)

    # A second preview, confirmed after it has expired.
    second = _preview_id(_post_upload(fake_site, [("november.pdf", PDF)]))
    fake_clock.advance(timedelta(minutes=61))
    response = _confirm(fake_site, second)

    assert response.status_code == 400
    assert EXPIRED in visible_text(response.text)
    assert _count(fake_site, Transaction) == 0


def test_cancel_removes_the_preview_and_returns_to_the_upload_page(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(*LINES)
    preview_id = _preview_id(_post_upload(fake_site, [("november.pdf", PDF)]))
    token = form_value(fake_site.client.get("/import").text, "csrf_token")

    response = fake_site.client.post(
        "/import/cancel",
        data={"csrf_token": token, "preview_id": preview_id},
        follow_redirects=False,
    )

    assert (response.status_code, response.headers["location"]) == (303, "/import")
    assert _count(fake_site, PendingImport) == 0
    assert _count(fake_site, Transaction) == 0
    assert fake_site.client.get(f"/import/preview/{preview_id}").status_code == 404


def test_an_unknown_import_has_no_done_page(fake_site: Site) -> None:
    assert fake_site.client.get("/import/done/12345").status_code == 404


def test_an_upload_clears_previews_that_expired(
    fake_site: Site, fake_pdf: FakePdfExtractor, fake_clock: FakeClock
) -> None:
    fake_pdf.pages = _pages(*LINES)
    _post_upload(fake_site, [("old.pdf", PDF)])
    fake_clock.advance(timedelta(minutes=90))

    _post_upload(fake_site, [("new.pdf", PDF)])

    assert _count(fake_site, PendingImport) == 1


# -- display settings ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("currency", "shown_date", "shown_amount"),
    [("USD", "03/04/2026", "$5.50"), ("EUR", "04/03/2026", "€5.50"), ("JPY", "2026-03-04", "¥6")],
)
def test_amounts_and_dates_follow_the_account(
    app_factory: AppFactory,
    fake_clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    tmp_path: Path,
    currency: str,
    shown_date: str,
    shown_amount: str,
) -> None:
    client = app_factory(clock=fake_clock, pdf_extractor=fake_pdf)
    site = Site(client, app_factory, fake_clock, tmp_path / "data")
    site.start(currency=currency)
    fake_pdf.pages = _pages("2026-03-04  EXAMPLE CAFE  5.50")

    page = client.get(_post_upload(site, [("cafe.pdf", PDF)]).headers["location"])

    row = read_preview(page.text).to_import[0]
    assert (row.iso_date, row.date, row.amount) == ("2026-03-04", shown_date, shown_amount)


# -- column check, stored layouts and the totals check -------------------------------------------

PERIOD_LINE = "Statement period  01 Nov 2026 to 30 Nov 2026"
SINGLE_AMOUNT_LINE = "06/11/2026  05/11/2026  0000  EXAMPLE CAFE HILLTON  $5.00"
SWAP = "Use the other date column"
NO_BALANCE = "There is no balance column"


def _layout_a(
    *extra: str, header: str = statements.LAYOUT_A_HEADER, merchant: str = "EXAMPLE"
) -> list[ExtractedPage]:
    """Layout A; a different ``merchant`` word gives rows that are not duplicates of the first."""
    lines = [line.replace("EXAMPLE", merchant) for line in statements.LAYOUT_A_LINES]
    return [ExtractedPage(1, [PERIOD_LINE, header, *lines, *extra])]


def _correct(
    site: Site, preview_id: str, file_index: int, correction: str, *, token: str | None = None
) -> Response:
    if token is None:
        token = form_value(site.client.get("/import").text, "csrf_token")
    response: Response = site.client.post(
        "/import/correct",
        data={
            "csrf_token": token,
            "preview_id": preview_id,
            "file_index": str(file_index),
            "correction": correction,
        },
        follow_redirects=False,
    )
    return response


def _shown(site: Site, preview_id: str) -> Response:
    response: Response = site.client.get(f"/import/preview/{preview_id}")
    return response


def _layouts(site: Site) -> list[tuple[str, str | None, bool | None]]:
    with _session_factory(site)() as session:
        return [
            (row.signature, row.date_choice, row.has_balance_column)
            for row in session.scalars(select(StatementLayout).order_by(StatementLayout.id))
        ]


def _expires_at(site: Site, preview_id: str) -> datetime:
    with _session_factory(site)() as session:
        pending = session.get(PendingImport, preview_id)
        assert pending is not None
        return pending.expires_at


def _upload_one(site: Site, name: str = "november.pdf") -> str:
    return _preview_id(_post_upload(site, [(name, PDF)]))


def test_the_correction_buttons_show_only_when_they_apply(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()
    text = visible_text(_shown(fake_site, _upload_one(fake_site)).text)
    assert SWAP in text
    assert NO_BALANCE in text

    fake_pdf.pages = _pages(*LINES)  # one date per line, no balance column
    text = visible_text(_shown(fake_site, _upload_one(fake_site)).text)
    assert SWAP not in text
    assert NO_BALANCE not in text


def test_using_the_other_date_column_re_reads_the_held_lines_without_the_pdf(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()
    preview_id = _upload_one(fake_site)
    before = read_preview(_shown(fake_site, preview_id).text)
    expires_at = _expires_at(fake_site, preview_id)
    assert before.to_import[0].iso_date == "2026-11-01"
    assert "Used the earlier date on each line" in before.date_column

    response = _correct(fake_site, preview_id, 0, "swap_date")

    assert (response.status_code, response.headers["location"]) == (
        303,
        f"/import/preview/{preview_id}#file-0",
    )
    after = read_preview(_shown(fake_site, preview_id).text)
    assert after.date_column == "Used the later date on each line"
    assert after.to_import[0].iso_date == "2026-11-03"
    assert fake_pdf.calls == ["november.pdf"]  # read once, at upload
    assert _expires_at(fake_site, preview_id) == expires_at
    assert _correct(fake_site, preview_id, 0, "swap_date").status_code == 303
    again = read_preview(_shown(fake_site, preview_id).text)
    assert again.to_import[0].iso_date == "2026-11-01"


def test_saying_there_is_no_balance_column_re_reads_the_lines(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a(SINGLE_AMOUNT_LINE)
    preview_id = _upload_one(fake_site)
    assert "A balance column was found and ignored" in visible_text(
        _shown(fake_site, preview_id).text
    )

    _correct(fake_site, preview_id, 0, "no_balance")

    page = _shown(fake_site, preview_id)
    text = visible_text(page.text)
    assert "No balance column found" in text
    assert NO_BALANCE not in text
    assert [row.amount for row in read_preview(page.text).to_import] == ["$5.00"]
    assert len(read_preview(page.text).unreadable) == 7  # the two-amount lines now fail


def test_a_correction_changes_only_that_file(fake_site: Site, fake_pdf: FakePdfExtractor) -> None:
    fake_pdf.pages_by_name = {
        "a.pdf": _layout_a(),
        "c.pdf": _pages(*LINES),
    }
    preview_id = _preview_id(_post_upload(fake_site, [("a.pdf", PDF), ("c.pdf", PDF)]))
    before = _shown(fake_site, preview_id)

    _correct(fake_site, preview_id, 0, "swap_date")

    after = _shown(fake_site, preview_id)
    first, second = read_preview(before.text).to_import, read_preview(after.text).to_import
    assert first[0].iso_date == "2026-11-01"
    assert second[0].iso_date == "2026-11-03"
    assert [row.iso_date for row in first[7:]] == [row.iso_date for row in second[7:]]
    assert len(first) == len(second) == 7 + len(LINES)


def test_a_stored_layout_is_used_on_the_next_upload_and_matches_loosely(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()
    first = _upload_one(fake_site)
    _correct(fake_site, first, 0, "swap_date")
    _confirm(fake_site, first)
    assert _layouts(fake_site) == [
        ("processed transaction card description amount balance", "later", None)
    ]

    loose = "  PROCESSED   transaction CARD   description   amount   balance "
    fake_pdf.pages = _layout_a(header=loose, merchant="SAMPLE")
    page = read_preview(_shown(fake_site, _upload_one(fake_site)).text)
    assert page.to_import[0].iso_date == "2026-11-03"  # no click needed

    fake_pdf.pages = _layout_a(
        header="Posted  Date  Card  Details  Amount  Balance", merchant="SAMPLE"
    )
    other = read_preview(_shown(fake_site, _upload_one(fake_site)).text)
    assert other.to_import[0].iso_date == "2026-11-01"  # a different header is not matched


def test_a_later_correction_updates_the_stored_layout_without_wiping_other_fields(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a(SINGLE_AMOUNT_LINE)
    first = _upload_one(fake_site)
    _correct(fake_site, first, 0, "swap_date")
    _confirm(fake_site, first)
    [(signature, date_choice, balance)] = _layouts(fake_site)
    assert (date_choice, balance) == ("later", None)

    fake_pdf.pages = _layout_a(SINGLE_AMOUNT_LINE.replace("EXAMPLE", "SAMPLE"), merchant="SAMPLE")
    second = _upload_one(fake_site)
    _correct(fake_site, second, 0, "no_balance")
    _confirm(fake_site, second)

    assert _layouts(fake_site) == [(signature, "later", False)]


def test_nothing_is_stored_without_a_correction_a_header_or_a_confirm(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()
    _confirm(fake_site, _upload_one(fake_site))  # confirmed with no correction
    assert _layouts(fake_site) == []

    cancelled = _upload_one(fake_site)
    _correct(fake_site, cancelled, 0, "swap_date")
    fake_site.client.post(
        "/import/cancel",
        data={
            "csrf_token": form_value(fake_site.client.get("/import").text, "csrf_token"),
            "preview_id": cancelled,
        },
    )
    assert _layouts(fake_site) == []

    headerless = [ExtractedPage(1, [PERIOD_LINE, *_layout_a()[0].lines[2:]])]
    fake_pdf.pages = headerless  # no header row: no signature
    no_header = _upload_one(fake_site)
    _correct(fake_site, no_header, 0, "swap_date")
    _confirm(fake_site, no_header)
    assert _layouts(fake_site) == []
    fake_pdf.pages = [ExtractedPage(1, [PERIOD_LINE, *_layout_a(merchant="SAMPLE")[0].lines[2:]])]
    assert (
        read_preview(_shown(fake_site, _upload_one(fake_site)).text).to_import[0].iso_date
        == "2026-11-01"
    )


def test_a_totals_mismatch_warns_with_both_amounts_and_import_stays_enabled(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [
        ExtractedPage(
            1,
            [
                "Total purchases    $1,195.20",
                statements.LAYOUT_A_HEADER,
                "01/11/2026  01/11/2026  0000  EXAMPLE FURNITURE OUTLET   $700.00   $700.00",
                "02/11/2026  02/11/2026  0000  EXAMPLE ELECTRONICS        $480.20 $1,180.20",
            ],
        )
    ]
    page = _shown(fake_site, _upload_one(fake_site))

    assert read_preview(page.text).warnings == [
        "Extracted purchases $1,180.20 don't match the statement's $1,195.20: "
        "some lines may have been missed"
    ]
    assert "disabled" not in page.text.split('action="/import/confirm"', 1)[1]


def test_a_credits_total_that_differs_warns_too(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [
        ExtractedPage(1, ["Total credits    $600.00", statements.LAYOUT_C_HEADER, *LINES])
    ]
    page = _shown(fake_site, _upload_one(fake_site))

    assert read_preview(page.text).warnings == [
        "Extracted credits $515.00 don't match the statement's $600.00: "
        "some lines may have been missed"
    ]


def test_no_warning_when_totals_match_or_are_not_printed(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = [
        ExtractedPage(
            1,
            [
                "Total purchases    $99.35",
                "Total credits    $515.00",
                statements.LAYOUT_C_HEADER,
                *LINES,
            ],
        )
    ]
    assert read_preview(_shown(fake_site, _upload_one(fake_site)).text).warnings == []

    fake_pdf.pages = _pages(*LINES)
    assert read_preview(_shown(fake_site, _upload_one(fake_site)).text).warnings == []


def test_a_correction_for_an_unknown_or_expired_preview_says_so(
    fake_site: Site, fake_pdf: FakePdfExtractor, fake_clock: FakeClock
) -> None:
    unknown = _correct(fake_site, "not-a-real-preview", 0, "swap_date")
    assert unknown.status_code == 404
    assert EXPIRED in visible_text(unknown.text)

    fake_pdf.pages = _layout_a()
    preview_id = _upload_one(fake_site)
    fake_clock.advance(timedelta(minutes=61))
    expired = _correct(fake_site, preview_id, 0, "swap_date")
    assert expired.status_code == 404
    assert EXPIRED in visible_text(expired.text)


@pytest.mark.parametrize(("index", "correction"), [(5, "swap_date"), (-1, "swap_date"), (0, "x")])
def test_a_bad_file_index_or_correction_is_a_404(
    fake_site: Site, fake_pdf: FakePdfExtractor, index: int, correction: str
) -> None:
    fake_pdf.pages = _layout_a()
    preview_id = _upload_one(fake_site)

    assert _correct(fake_site, preview_id, index, correction).status_code == 404


def test_an_unreadable_file_cannot_be_corrected(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {"good.pdf": _layout_a(), "empty.pdf": _pages("Page 1 of 1")}
    preview_id = _preview_id(_post_upload(fake_site, [("good.pdf", PDF), ("empty.pdf", PDF)]))

    assert _correct(fake_site, preview_id, 1, "swap_date").status_code == 404


NOT_APPLICABLE = "That correction doesn't apply to this statement"
KEPT_PREVIOUS = "That change would leave no transactions, so the previous reading was kept"
FORGET = "Forget this statement layout"
CLEAR_PATH = "/import/layout/clear"


def _notices(response: Response) -> list[list[str]]:
    """The correction notices inside each file section, one list per section."""
    return [
        [notice.text for notice in section.nested if notice.testid == "correction-notice"]
        for section in elements_with_testid(response.text, "file-section")
    ]


def test_each_file_section_has_its_id_and_test_id_separated_by_a_space(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()

    page = _shown(fake_site, _upload_one(fake_site))

    assert page.status_code == 200
    assert 'id="file-0" data-testid="file-section"' in page.text


def test_a_correction_that_would_leave_nothing_keeps_the_reading_and_says_so(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {"a.pdf": _layout_a(), "c.pdf": _pages(*LINES)}
    preview_id = _preview_id(_post_upload(fake_site, [("a.pdf", PDF), ("c.pdf", PDF)]))
    before = read_preview(_shown(fake_site, preview_id).text)
    expires_at = _expires_at(fake_site, preview_id)

    response = _correct(fake_site, preview_id, 0, "no_balance")  # every line has a balance

    assert response.status_code == 400
    assert _notices(response) == [[KEPT_PREVIOUS], []]
    shown = read_preview(response.text)
    assert [row.iso_date for row in shown.to_import] == [row.iso_date for row in before.to_import]
    assert "A balance column was found and ignored" in visible_text(response.text)
    assert _expires_at(fake_site, preview_id) == expires_at
    assert read_preview(_shown(fake_site, preview_id).text).to_import == before.to_import
    assert _layouts(fake_site) == []


@pytest.mark.parametrize("correction", ["swap_date", "no_balance"])
def test_a_correction_that_does_not_apply_is_refused_in_that_files_section(
    fake_site: Site, fake_pdf: FakePdfExtractor, correction: str
) -> None:
    fake_pdf.pages_by_name = {"a.pdf": _layout_a(), "c.pdf": _pages(*LINES)}
    preview_id = _preview_id(_post_upload(fake_site, [("a.pdf", PDF), ("c.pdf", PDF)]))
    before = _shown(fake_site, preview_id)

    response = _correct(fake_site, preview_id, 1, correction)

    assert response.status_code == 400
    assert _notices(response) == [[], [NOT_APPLICABLE]]
    assert read_preview(response.text).to_import == read_preview(before.text).to_import
    assert read_preview(_shown(fake_site, preview_id).text).to_import == (
        read_preview(before.text).to_import
    )


def test_a_balance_correction_cannot_be_repeated(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a(SINGLE_AMOUNT_LINE)
    preview_id = _upload_one(fake_site)
    assert _correct(fake_site, preview_id, 0, "no_balance").status_code == 303

    again = _correct(fake_site, preview_id, 0, "no_balance")

    assert again.status_code == 400
    assert _notices(again) == [[NOT_APPLICABLE]]


def _stored_layout_preview(site: Site, fake_pdf: FakePdfExtractor) -> str:
    """Store a corrected layout, then upload a different file with the same header row."""
    fake_pdf.pages = _layout_a()
    first = _upload_one(site)
    _correct(site, first, 0, "swap_date")
    _confirm(site, first)
    fake_pdf.pages = _layout_a(merchant="SAMPLE")
    return _upload_one(site, "december.pdf")


def test_the_forget_layout_button_shows_only_when_a_layout_is_stored(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _layout_a()
    first = _upload_one(fake_site)
    assert FORGET not in visible_text(_shown(fake_site, first).text)
    _correct(fake_site, first, 0, "swap_date")
    _confirm(fake_site, first)

    fake_pdf.pages = _pages(*LINES)  # a different header row: nothing stored for it
    assert FORGET not in visible_text(_shown(fake_site, _upload_one(fake_site, "b.pdf")).text)

    fake_pdf.pages = _layout_a(merchant="SAMPLE")
    page = _shown(fake_site, _upload_one(fake_site, "c.pdf"))
    assert FORGET in visible_text(page.text)
    assert len(forms_by_action(page.text, CLEAR_PATH)) == 1


def test_forgetting_a_layout_deletes_it_and_reads_the_file_as_an_unstored_statement(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    preview_id = _stored_layout_preview(fake_site, fake_pdf)
    page = _shown(fake_site, preview_id)
    assert read_preview(page.text).to_import[0].iso_date == "2026-11-03"  # the stored layout
    [form] = forms_by_action(page.text, CLEAR_PATH)
    assert form["preview_id"] == preview_id
    expires_at = _expires_at(fake_site, preview_id)

    response = fake_site.client.post(CLEAR_PATH, data=form, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (
        303,
        f"/import/preview/{preview_id}#file-0",
    )
    assert _layouts(fake_site) == []
    after = _shown(fake_site, preview_id)
    assert read_preview(after.text).to_import[0].iso_date == "2026-11-01"
    assert FORGET not in visible_text(after.text)
    assert _expires_at(fake_site, preview_id) == expires_at
    _confirm(fake_site, preview_id)
    assert _layouts(fake_site) == []  # the dropped correction is not stored again


def test_forget_layout_needs_a_real_file_and_a_live_preview(
    fake_site: Site, fake_pdf: FakePdfExtractor, fake_clock: FakeClock
) -> None:
    preview_id = _stored_layout_preview(fake_site, fake_pdf)
    token = form_value(fake_site.client.get("/import").text, "csrf_token")

    for index in ("5", "-1"):
        bad = fake_site.client.post(
            CLEAR_PATH,
            data={"csrf_token": token, "preview_id": preview_id, "file_index": index},
            follow_redirects=False,
        )
        assert bad.status_code == 404
    assert len(_layouts(fake_site)) == 1

    fake_clock.advance(timedelta(minutes=61))
    expired = fake_site.client.post(
        CLEAR_PATH,
        data={"csrf_token": token, "preview_id": preview_id, "file_index": "0"},
        follow_redirects=False,
    )
    assert expired.status_code == 404
    assert EXPIRED in visible_text(expired.text)
    assert len(_layouts(fake_site)) == 1


def test_an_unreadable_file_has_nothing_to_forget(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages_by_name = {"good.pdf": _layout_a(), "empty.pdf": _pages("Page 1 of 1")}
    preview_id = _preview_id(_post_upload(fake_site, [("good.pdf", PDF), ("empty.pdf", PDF)]))
    token = form_value(fake_site.client.get("/import").text, "csrf_token")

    response = fake_site.client.post(
        CLEAR_PATH,
        data={"csrf_token": token, "preview_id": preview_id, "file_index": "1"},
        follow_redirects=False,
    )

    assert response.status_code == 404


# -- access control ----------------------------------------------------------------------------

GET_ROUTES = ["/import", "/import/preview/anything", "/import/done/1"]
POST_ROUTES = ["/import", "/import/confirm", "/import/cancel", "/import/correct", CLEAR_PATH]


@pytest.mark.parametrize("path", GET_ROUTES)
def test_pages_redirect_to_login_when_logged_out(fake_site: Site, path: str) -> None:
    fake_site.client.cookies.clear()

    response = fake_site.client.get(path, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", POST_ROUTES)
def test_posts_redirect_to_login_when_logged_out(fake_site: Site, path: str) -> None:
    fake_site.client.cookies.clear()
    pre_login = form_value(fake_site.client.get("/login").text, "csrf_token")

    response = fake_site.client.post(
        path, data={"csrf_token": pre_login, "preview_id": "x"}, follow_redirects=False
    )

    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize(
    "path", ["/import/confirm", "/import/cancel", "/import/correct", CLEAR_PATH]
)
def test_form_posts_without_a_csrf_token_are_forbidden(fake_site: Site, path: str) -> None:
    response = fake_site.client.post(path, data={"preview_id": "x"}, follow_redirects=False)

    assert response.status_code == 403


def test_an_upload_without_a_csrf_token_is_forbidden_and_nothing_is_read(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    response = fake_site.client.post(
        "/import", files=[("files", ("a.pdf", PDF, "application/pdf"))], follow_redirects=False
    )

    assert response.status_code == 403
    assert fake_pdf.calls == []
    assert _count(fake_site, PendingImport) == 0


def test_an_upload_with_a_wrong_csrf_token_is_forbidden(fake_site: Site) -> None:
    forged = "forged." + "0" * 64
    response = _post_upload(fake_site, [("a.pdf", PDF)], token=forged)

    assert response.status_code == 403


def test_a_body_over_the_cap_is_refused_with_413(
    fake_site: Site, fake_pdf: FakePdfExtractor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(middleware, "MAX_UPLOAD_BODY_BYTES", 5_000)

    response = _post_upload(fake_site, [("big.pdf", PDF + b"0" * 10_000)])

    assert response.status_code == 413
    assert "too big" in visible_text(response.text)
    assert fake_pdf.calls == []


def test_a_body_just_under_the_cap_is_read(
    fake_site: Site, fake_pdf: FakePdfExtractor, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_pdf.pages = _pages(*LINES)
    monkeypatch.setattr(middleware, "MAX_UPLOAD_BODY_BYTES", 20_000)

    assert _post_upload(fake_site, [("small.pdf", PDF + b"0" * 5_000)]).status_code == 303


# -- what is kept and what is logged -----------------------------------------------------------


def test_pdfs_are_never_written_to_disk_or_the_database(site: Site, tmp_path: Path) -> None:
    site.start()
    path = statements.layout_c(tmp_path, "keepsake.pdf", ["2026-11-01  EXAMPLE CAFE  5.50"])
    site.confirm(site.upload(path))

    kept = [p for p in site.data_dir.rglob("*") if p.is_file()]
    assert not [p for p in kept if p.suffix == ".pdf"]
    assert all(b"%PDF-" not in p.read_bytes() for p in kept)


def test_the_import_path_logs_no_names_descriptions_or_amounts(
    site: Site, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    site.start()
    path = statements.layout_c(
        tmp_path,
        "secretstatement.pdf",
        [
            "2026-11-01  EXAMPLE STREAMING SERVICE  16.99",
            "2026-11-04  EXAMPLE HARDWARE STORE  (42.00)",
        ],
    )
    caplog.set_level(logging.DEBUG)

    preview = site.upload(path)
    site.client.get(f"/import/preview/{preview.token}")
    site.confirm(preview)

    text = caplog.text
    assert "Import preview created" in text
    assert "Import confirmed" in text
    for secret in (
        "secretstatement",
        "EXAMPLE STREAMING",
        "HARDWARE",
        "16.99",
        "1699",
        "42.00",
        "%PDF",
    ):
        assert secret not in text, secret


# -- duplicates -----------------------------------------------------------------------------------

CAFE = "2026-11-05  EXAMPLE CAFE HILLTON  5.50"
BAKERY = "2026-11-06  EXAMPLE BAKERY HILLTON  7.25"


def _import_lines(site: Site, fake_pdf: FakePdfExtractor, *lines: str) -> None:
    fake_pdf.pages = _pages(*lines)
    _confirm(site, _upload_one(site))


def test_a_repeat_upload_lists_the_duplicates_and_disables_the_button(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    _import_lines(fake_site, fake_pdf, CAFE, BAKERY)

    page = _shown(fake_site, _upload_one(fake_site))

    text = visible_text(page.text)
    assert "Duplicates skipped · 2" in text
    assert "2 duplicates" in text
    assert "0 to import" in text
    assert "Already imported" in text
    assert "duplicates skipped" in text  # the stat card
    assert [row.amount for row in read_preview(page.text).duplicates] == ["$5.50", "$7.25"]
    section = elements_with_testid(page.text, "file-section")[0]
    assert "open" not in section.attrs
    button = page.text.split("Nothing to import")[0].rsplit("<button", 1)[1]
    assert "disabled" in button


def test_one_duplicate_is_singular_and_a_partly_new_file_shows_both_blocks(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    _import_lines(fake_site, fake_pdf, CAFE)
    fake_pdf.pages = _pages(CAFE, BAKERY)

    page = _shown(fake_site, _upload_one(fake_site))

    text = visible_text(page.text)
    assert "1 duplicate" in text
    assert "1 duplicates" not in text
    assert "Duplicates skipped · 1" in text
    assert "To import · 1" in text
    assert "Import 1 transaction" in text
    preview = read_preview(page.text)
    assert [row.amount for row in preview.to_import] == ["$7.25"]
    assert [row.amount for row in preview.duplicates] == ["$5.50"]
    section = elements_with_testid(page.text, "file-section")[0]
    assert "open" in section.attrs


def test_duplicates_match_on_original_values_even_after_the_row_was_changed(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    _import_lines(fake_site, fake_pdf, CAFE)
    with _session_factory(fake_site)() as session:
        stored = session.scalars(select(Transaction)).one()
        stored.date = stored.date.replace(day=20)
        stored.amount_minor = 999
        stored.type = "refund"
        stored.merchant = "Renamed"
        session.commit()

    again = read_preview(_shown(fake_site, _upload_one(fake_site)).text)
    assert (len(again.to_import), len(again.duplicates)) == (0, 1)

    # A transaction whose changed values equal the upload is not matched: originals differ.
    fake_pdf.pages = _pages("2026-11-20  EXAMPLE CAFE HILLTON  9.99")
    other = read_preview(_shown(fake_site, _upload_one(fake_site)).text)
    assert (len(other.to_import), len(other.duplicates)) == (1, 0)


def test_a_preview_that_became_all_duplicates_cannot_be_confirmed(
    fake_site: Site, fake_pdf: FakePdfExtractor
) -> None:
    fake_pdf.pages = _pages(CAFE)
    first = _upload_one(fake_site)
    second = _upload_one(fake_site)
    _confirm(fake_site, first)
    assert _count(fake_site, Transaction) == 1

    response = _confirm(fake_site, second)

    assert response.status_code != 303 or "/import/done" not in response.headers["location"]
    assert _count(fake_site, Transaction) == 1
    assert _count(fake_site, ImportBatch) == 1


def test_reading_an_unreadable_pdf_logs_no_file_name(
    site: Site, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    site.start()
    caplog.set_level(logging.DEBUG)

    site.upload(statements.image_only(tmp_path, "secretscan.pdf"))

    assert "secretscan" not in caplog.text
