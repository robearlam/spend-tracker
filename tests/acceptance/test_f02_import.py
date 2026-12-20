"""PRD Feature 2: PDF credit card statement import (generic reader, preview and corrections).

Every statement is a synthetic PDF built by ``tests/support/statements.py`` and read by the real
pdfplumber adapter. The PRD's check against a local real statement is not a committed test.
"""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.site import Site

PENDING_READER = "pending: F2 statement reader and import preview"
PENDING_CORRECTION = "pending: F2 column check and statement layouts"
PENDING_TOTALS = "pending: F2 statement totals check"
UNREADABLE = "Couldn't read any transactions from this PDF"


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_layout_a_example(site: Site, tmp_path: Path) -> None:
    """PRD F2: Layout A -> 7 transactions; October supermarket; November spend $93.35."""
    site.start()
    preview = site.upload(statements.layout_a(tmp_path, "november.pdf"))
    rows = preview.to_import
    assert len(rows) == 7
    purchases = [row for row in rows if row.kind == "Purchase"]
    assert [row.amount for row in purchases] == ["$2.00", "$55.35", "$13.00", "$38.00", "$84.25"]
    assert [row.iso_date for row in purchases] == [
        "2026-11-01",
        "2026-11-01",
        "2026-11-01",
        "2026-11-01",
        "2026-10-31",
    ]
    assert [(row.kind, row.amount, row.iso_date) for row in rows[5:]] == [
        ("Refund", "$15.00", "2026-11-04"),
        ("Repayment", "$1,000.00", "2026-11-10"),
    ]
    providores = [row for row in rows if "EXAMPLE PROVIDORE" in row.description]
    assert len(providores) == 2  # both identical rows are kept
    site.confirm(preview)
    assert site.dashboard("2026-11").total == "$93.35"
    assert site.dashboard("2026-10").total == "$84.25"


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_layout_b_example(site: Site, tmp_path: Path) -> None:
    """PRD F2: Layout B (text months, no balance, minus credits), period 01 Nov to 30 Nov 2026."""
    site.start()
    preview = site.upload(statements.layout_b(tmp_path, "november.pdf"))
    assert [(row.iso_date, row.kind, row.amount) for row in preview.to_import] == [
        ("2026-11-01", "Purchase", "$5.50"),
        ("2026-11-02", "Purchase", "$72.10"),
        ("2026-11-03", "Refund", "$20.00"),
        ("2026-11-05", "Repayment", "$500.00"),
    ]


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_layout_c_example(site: Site, tmp_path: Path) -> None:
    """PRD F2: Layout C (ISO dates, parentheses credits) -> purchase 16.99 and refund $42.00."""
    site.start()
    preview = site.upload(statements.layout_c(tmp_path, "november.pdf"))
    assert [(row.iso_date, row.kind, row.amount) for row in preview.to_import] == [
        ("2026-11-01", "Purchase", "$16.99"),
        ("2026-11-04", "Refund", "$42.00"),
    ]


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_foreign_currency_amount_is_ignored(site: Site, tmp_path: Path) -> None:
    """PRD F2: `... EXAMPLE APP STORE USD 10.00 $15.40 $1,207.25` -> one purchase of $15.40."""
    site.start(currency="AUD")
    line = "06/11/2026  04/11/2026  0000  EXAMPLE APP STORE USD 10.00   $15.40   $1,207.25"
    preview = site.upload(statements.layout_a(tmp_path, "foreign.pdf", [line]))
    assert [(row.iso_date, row.kind, row.amount) for row in preview.to_import] == [
        ("2026-11-04", "Purchase", "$15.40")
    ]


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_numeric_dates_are_read_month_first_for_us_users(site: Site, tmp_path: Path) -> None:
    """PRD F2: `03/04/2026  EXAMPLE CAFE  5.50` for a MM/DD/YYYY user -> 4 March 2026."""
    site.start(currency="USD")
    path = statements.layout_c(tmp_path, "cafe.pdf", ["03/04/2026  EXAMPLE CAFE  5.50"])
    assert [row.iso_date for row in site.upload(path).to_import] == ["2026-03-04"]


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_numeric_dates_are_read_day_first_for_other_users(site: Site, tmp_path: Path) -> None:
    """PRD F2: `03/04/2026  EXAMPLE CAFE  5.50` for a DD/MM/YYYY user -> 3 April 2026."""
    site.start(currency="AUD")
    path = statements.layout_c(tmp_path, "cafe.pdf", ["03/04/2026  EXAMPLE CAFE  5.50"])
    assert [row.iso_date for row in site.upload(path).to_import] == ["2026-04-03"]


@pytest.mark.skip(reason=PENDING_CORRECTION)
def test_f02_date_column_correction_is_remembered_for_the_layout(
    site: Site, tmp_path: Path
) -> None:
    """PRD F2: wrong date column -> user switches, imports; next statement with the same headers
    uses the corrected column without asking."""
    site.start()
    first = site.upload(statements.layout_a(tmp_path, "november.pdf"))
    assert first.to_import[0].iso_date == "2026-11-01"  # the reader's default: the earlier date
    swapped = site.swap_date_column(first)
    assert swapped.to_import[0].iso_date == "2026-11-03"
    site.confirm(swapped)

    december = statements.layout_a(
        tmp_path,
        "december.pdf",
        ["04/12/2026  02/12/2026  0000  EXAMPLE HARDWARE STORE            $30.00   $30.00"],
        period="01 Dec 2026 to 31 Dec 2026",
    )
    second = site.upload(december)
    assert [row.iso_date for row in second.to_import] == ["2026-12-04"]


@pytest.mark.skip(reason=PENDING_TOTALS)
def test_f02_totals_mismatch_warns_but_can_still_be_imported(site: Site, tmp_path: Path) -> None:
    """PRD F2: statement purchases total $1,195.20, extracted $1,180.20 -> warning; can import."""
    site.start()
    lines = [
        "01/11/2026  01/11/2026  0000  EXAMPLE FURNITURE OUTLET   $700.00   $700.00",
        "02/11/2026  02/11/2026  0000  EXAMPLE ELECTRONICS        $480.20 $1,180.20",
    ]
    path = statements.layout_a(
        tmp_path, "november.pdf", lines, summary=["Total purchases    $1,195.20"]
    )
    preview = site.upload(path)
    assert len(preview.to_import) == 2
    warning = " ".join(preview.warnings)
    assert "$1,180.20" in warning
    assert "$1,195.20" in warning
    assert "don't match" in warning
    site.confirm(preview)
    assert len(site.transactions("2026-11")) == 2


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_pdf_without_transaction_lines_saves_nothing(site: Site, tmp_path: Path) -> None:
    """PRD F2: a PDF with no lines that look like transactions -> `Couldn't read any ...`."""
    site.start()
    preview = site.upload(statements.no_transactions(tmp_path))
    assert UNREADABLE in preview.text
    assert preview.to_import == []
    assert site.transactions() == []


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_image_only_pdf_saves_nothing(site: Site, tmp_path: Path) -> None:
    """PRD F2: an image-only PDF -> `Couldn't read any transactions from this PDF`."""
    site.start()
    preview = site.upload(statements.image_only(tmp_path))
    assert UNREADABLE in preview.text
    assert preview.to_import == []
    assert site.transactions() == []


@pytest.mark.skip(reason=PENDING_READER)
def test_f02_twelve_statements_are_previewed_and_imported_together(
    site: Site, tmp_path: Path
) -> None:
    """PRD F2: uploading 12 statements at once -> all 12 previewed together, one confirm."""
    site.start()
    paths = [
        statements.layout_c(
            tmp_path, f"2026-{month:02d}.pdf", [f"2026-{month:02d}-05  EXAMPLE SHOP {month}  10.00"]
        )
        for month in range(1, 13)
    ]
    preview = site.upload(*paths)
    assert len(preview.to_import) == 12
    site.confirm(preview)
    assert len(site.transactions()) == 12
