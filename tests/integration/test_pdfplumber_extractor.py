"""The real pdfplumber adapter on generated PDFs, end to end through ``read_statement``."""

from datetime import date
from pathlib import Path
from typing import Any

import pdfplumber
import pytest
from fpdf import FPDF

from spend_tracker.domain.errors import UnreadablePdfError
from spend_tracker.domain.statement_reader import (
    ReaderOptions,
    StatementReadResult,
    read_statement,
)
from spend_tracker.domain.thresholds import PDF_PAGE_CAP
from spend_tracker.domain.transaction_type import TransactionType
from spend_tracker.pdf.extractor import PdfplumberExtractor
from tests.support import statements

OPTIONS = ReaderOptions(date_format="DD/MM/YYYY", currency="AUD")


def read(path: Path) -> StatementReadResult:
    document = PdfplumberExtractor().extract(path.name, path.read_bytes())
    return read_statement(document, OPTIONS)


def test_layout_a_is_read_end_to_end(tmp_path: Path) -> None:
    result = read(statements.layout_a(tmp_path, "a.pdf", summary=["Total purchases  $192.60"]))
    assert len(result.transactions) == 7
    assert [t.amount_minor for t in result.transactions][:5] == [200, 5535, 1300, 3800, 8425]
    assert result.transactions[4].date == date(2026, 10, 31)
    assert result.transactions[5].type is TransactionType.REFUND
    assert result.transactions[6].type is TransactionType.REPAYMENT
    assert result.interpretation.balance_column_found
    assert result.totals.purchases_minor == 19260
    assert result.layout_signature == "processed transaction card description amount balance"
    assert result.unreadable == []


def test_layout_b_is_read_end_to_end(tmp_path: Path) -> None:
    result = read(statements.layout_b(tmp_path, "b.pdf"))
    assert [(t.date, t.type, t.amount_minor) for t in result.transactions] == [
        (date(2026, 11, 1), TransactionType.PURCHASE, 550),
        (date(2026, 11, 2), TransactionType.PURCHASE, 7210),
        (date(2026, 11, 3), TransactionType.REFUND, 2000),
        (date(2026, 11, 5), TransactionType.REPAYMENT, 50000),
    ]
    assert not result.interpretation.balance_column_found


def test_layout_c_is_read_end_to_end(tmp_path: Path) -> None:
    result = read(statements.layout_c(tmp_path, "c.pdf"))
    assert [(t.date, t.type, t.amount_minor) for t in result.transactions] == [
        (date(2026, 11, 1), TransactionType.PURCHASE, 1699),
        (date(2026, 11, 4), TransactionType.REFUND, 4200),
    ]
    assert result.period is None


def test_a_pdf_with_no_transaction_lines_extracts_but_reads_as_nothing(tmp_path: Path) -> None:
    result = read(statements.no_transactions(tmp_path))
    assert result.transactions == []
    assert result.unreadable == []
    assert result.period is not None


def _count_table_reads(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Wrap pdfplumber's table finder so a test can see how often it ran."""
    calls: list[int] = []
    original = pdfplumber.page.Page.extract_tables

    def counting(self: pdfplumber.page.Page, *args: Any, **kwargs: Any) -> Any:
        calls.append(self.page_number)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pdfplumber.page.Page, "extract_tables", counting)
    return calls


def test_tables_are_not_read_when_a_text_line_is_the_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _count_table_reads(monkeypatch)
    result = read(statements.layout_b(tmp_path, "b.pdf"))
    assert calls == []
    assert result.layout_signature == "date description amount"


def test_tables_are_still_read_when_no_text_line_is_a_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _count_table_reads(monkeypatch)
    path = statements.statement(tmp_path, "headerless.pdf", statements.LAYOUT_C_LINES)
    document = PdfplumberExtractor().extract(path.name, path.read_bytes())
    assert calls == [1]
    assert [page.number for page in document.pages] == [1]


def test_pages_are_numbered_from_one(tmp_path: Path) -> None:
    path = statements.layout_c(tmp_path, "c.pdf")
    document = PdfplumberExtractor().extract("c.pdf", path.read_bytes())
    assert [page.number for page in document.pages] == [1]


def test_an_image_only_pdf_is_unreadable(tmp_path: Path) -> None:
    path = statements.image_only(tmp_path)
    with pytest.raises(UnreadablePdfError):
        PdfplumberExtractor().extract(path.name, path.read_bytes())


@pytest.mark.parametrize("content", [b"", b"not a pdf at all", b"%PDF-1.7\ngarbage\x00\x01"])
def test_bytes_that_are_not_a_pdf_are_unreadable(content: bytes) -> None:
    with pytest.raises(UnreadablePdfError) as raised:
        PdfplumberExtractor().extract("x.pdf", content)
    assert raised.value.message == "Couldn't read any transactions from this PDF"


def test_a_truncated_pdf_is_unreadable(tmp_path: Path) -> None:
    content = statements.layout_a(tmp_path, "a.pdf").read_bytes()
    with pytest.raises(UnreadablePdfError):
        PdfplumberExtractor().extract("a.pdf", content[: len(content) // 3])


def test_a_pdf_over_the_page_cap_is_refused(tmp_path: Path) -> None:
    pdf = FPDF(format="A4")
    pdf.set_font("Courier", size=8)
    for number in range(PDF_PAGE_CAP + 1):
        pdf.add_page()
        pdf.cell(text=f"2026-11-01  EXAMPLE SHOP {number}  5.00")
    with pytest.raises(UnreadablePdfError):
        PdfplumberExtractor().extract("long.pdf", bytes(pdf.output()))
