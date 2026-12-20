"""Synthetic statement PDFs for tests (fpdf2). Fictional merchants only, card ``0000``.

Every transaction line is written as one line of monospaced text, laid out the way the PRD shows
it, so the real pdfplumber adapter reads it back as one text line. Nothing here is derived from a
real statement.
"""

from collections.abc import Sequence
from pathlib import Path

from fpdf import FPDF
from PIL import Image

# PRD F2, Layout A: two dates, card digits, ``CR`` credits, running balance.
LAYOUT_A_HEADER = (
    "Processed     Transaction   Card  Description                              Amount      Balance"
)
LAYOUT_A_LINES = [
    "03/11/2026  01/11/2026  0000  EXAMPLE CARAVAN PARK BRIGHTVALE          $2.00   $1,002.00",
    "03/11/2026  01/11/2026  0000  SQ *EXAMPLE WINE CELLARS BRIGHTVALE     $55.35   $1,057.35",
    "03/11/2026  01/11/2026  0000  SQ *EXAMPLE PROVIDORE HILLTON           $13.00   $1,070.35",
    "03/11/2026  01/11/2026  0000  SQ *EXAMPLE PROVIDORE HILLTON           $38.00   $1,108.35",
    "04/11/2026  31/10/2026  0000  EXAMPLE SUPERMARKET NORTHTOWN           $84.25   $1,192.60",
    "05/11/2026  04/11/2026  0000  EXAMPLE ONLINE MARKETPLACE              $15.00 CR $1,177.60",
    "10/11/2026  10/11/2026  0000  PAYMENT - THANK YOU                  $1,000.00 CR   $177.60",
]
# PRD F2, Layout B: one date with a text month, no balance, minus-sign credits.
LAYOUT_B_HEADER = "Date     Description                         Amount"
LAYOUT_B_LINES = [
    "01 Nov   EXAMPLE CAFE HILLTON             5.50",
    "02 Nov   EXAMPLE FUEL NORTHTOWN          72.10",
    "03 Nov   EXAMPLE ONLINE MARKETPLACE     -20.00",
    "05 Nov   PAYMENT RECEIVED - THANK YOU  -500.00",
]
# PRD F2, Layout C: ISO dates, parentheses credits, no card digits, no balance.
LAYOUT_C_HEADER = "Date        Description                    Amount"
LAYOUT_C_LINES = [
    "2026-11-01  EXAMPLE STREAMING SERVICE      16.99",
    "2026-11-04  EXAMPLE HARDWARE STORE        (42.00)",
]


def _render(
    path: Path,
    *,
    title: str,
    header: str | None,
    lines: Sequence[str],
    period: str | None,
    summary: Sequence[str],
) -> Path:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Courier", size=8)
    pdf.set_margins(left=12, top=15, right=12)
    pdf.set_xy(12, 15)
    pdf.cell(text=title, new_x="LMARGIN", new_y="NEXT")
    if period is not None:
        pdf.cell(text=f"Statement period  {period}", new_x="LMARGIN", new_y="NEXT")
    for line in summary:
        pdf.cell(text=line, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(text=" ", new_x="LMARGIN", new_y="NEXT")
    if header is not None:
        pdf.cell(text=header, new_x="LMARGIN", new_y="NEXT")
    for line in lines:
        pdf.cell(text=line, new_x="LMARGIN", new_y="NEXT")
    path.write_bytes(bytes(pdf.output()))
    return path


def statement(
    directory: Path,
    name: str,
    lines: Sequence[str],
    *,
    header: str | None = None,
    period: str | None = None,
    summary: Sequence[str] = (),
) -> Path:
    """Write a text-based statement PDF with the given transaction lines and return its path."""
    return _render(
        directory / name,
        title="EXAMPLE CARD STATEMENT",
        header=header,
        lines=lines,
        period=period,
        summary=summary,
    )


def layout_a(
    directory: Path,
    name: str,
    lines: Sequence[str] = LAYOUT_A_LINES,
    *,
    period: str | None = "01 Nov 2026 to 30 Nov 2026",
    summary: Sequence[str] = (),
) -> Path:
    return statement(directory, name, lines, header=LAYOUT_A_HEADER, period=period, summary=summary)


def layout_b(
    directory: Path,
    name: str,
    lines: Sequence[str] = LAYOUT_B_LINES,
    *,
    period: str | None = "01 Nov 2026 to 30 Nov 2026",
    summary: Sequence[str] = (),
) -> Path:
    return statement(directory, name, lines, header=LAYOUT_B_HEADER, period=period, summary=summary)


def layout_c(
    directory: Path,
    name: str,
    lines: Sequence[str] = LAYOUT_C_LINES,
    *,
    period: str | None = None,
    summary: Sequence[str] = (),
) -> Path:
    return statement(directory, name, lines, header=LAYOUT_C_HEADER, period=period, summary=summary)


def no_transactions(directory: Path, name: str = "no-transactions.pdf") -> Path:
    """A text PDF with headings and notices but no line that looks like a transaction."""
    return statement(
        directory,
        name,
        ["Interest is charged on the closing balance.", "Page 1 of 1"],
        period="01 Nov 2026 to 30 Nov 2026",
    )


def image_only(directory: Path, name: str = "image-only.pdf") -> Path:
    """A PDF whose only content is a picture, so there is no text to read."""
    pdf = FPDF(format="A4")
    pdf.add_page()
    pdf.image(Image.new("RGB", (200, 120), "white"), x=10, y=10, w=100)
    path = directory / name
    path.write_bytes(bytes(pdf.output()))
    return path
