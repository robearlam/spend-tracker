"""The synthetic statement builders produce PDFs that pdfplumber reads back line by line."""

from pathlib import Path

import pdfplumber

from tests.support import statements


def _lines(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [" ".join(line["text"].split()) for line in pdf.pages[0].extract_text_lines()]


def test_layout_a_lines_are_read_back_as_single_lines(tmp_path: Path) -> None:
    path = statements.layout_a(tmp_path, "a.pdf", summary=["Total purchases $1,195.20"])
    lines = _lines(path)
    for expected in statements.LAYOUT_A_LINES:
        assert " ".join(expected.split()) in lines
    assert "Total purchases $1,195.20" in lines


def test_layout_b_and_c_lines_are_read_back(tmp_path: Path) -> None:
    b_lines = _lines(statements.layout_b(tmp_path, "b.pdf"))
    c_lines = _lines(statements.layout_c(tmp_path, "c.pdf"))
    for expected in statements.LAYOUT_B_LINES:
        assert " ".join(expected.split()) in b_lines
    for expected in statements.LAYOUT_C_LINES:
        assert " ".join(expected.split()) in c_lines


def test_image_only_pdf_has_no_text(tmp_path: Path) -> None:
    with pdfplumber.open(statements.image_only(tmp_path)) as pdf:
        assert not (pdf.pages[0].extract_text() or "").strip()
