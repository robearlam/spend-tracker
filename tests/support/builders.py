"""Test data through the product's own front door: generated statement PDFs, really imported.

Nothing here inserts rows by hand. ``import_rows`` writes a Layout C statement (ISO dates, one
amount per line, credits with a leading minus), uploads it and confirms the import, exactly as a
user would. Fictional merchants only.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from tests.support import statements
from tests.support.site import Preview, Site

Row = tuple[str, str, str]  # (ISO date, description as printed, amount such as "54.20" or "-15.00")

# The design mockups' fictional statements: (day, month, description, amount, is credit).
DesignLine = tuple[int, int, str, str, bool]
DESIGN_HISTORY: dict[str, tuple[str, list[DesignLine]]] = {
    "statement-2026-09.pdf": (
        "16 Aug 2026 to 15 Sep 2026",
        [
            (3, 9, "FRESHWAY SUPERMARKET 3021", "$96.40", False),
            (6, 9, "METRO FUEL 0412", "$68.20", False),
            (9, 9, "STREAMBOX.COM", "$18.99", False),
            (12, 9, "PAYMENT - THANK YOU", "$900.00", True),
        ],
    ),
    "statement-2026-10.pdf": (
        "16 Sep 2026 to 15 Oct 2026",
        [
            (18, 9, "LANTERN NOODLE HOUSE", "$42.10", False),
            (22, 9, "PAPERBARK HOME STORE", "$212.50", False),
            (30, 9, "CORNER BAKERY", "$5.50", False),
            (11, 10, "PAYMENT - THANK YOU", "$1,200.00", True),
        ],
    ),
    "statement-2026-11.pdf": (
        "16 Oct 2026 to 15 Nov 2026",
        [
            (17, 10, "FRESHWAY SUPERMARKET 3021", "$101.15", False),
            (24, 10, "METRO FUEL 0412", "$71.80", False),
            (2, 11, "STREAMBOX.COM", "$18.99", False),
            (8, 11, "ONLINE MARKETPLACE AU", "$22.00", True),
        ],
    ),
}
DESIGN_NEXT: dict[str, tuple[str, list[DesignLine]]] = {
    "statement-2026-12.pdf": (
        "16 Nov 2026 to 15 Dec 2026",
        [
            (15, 12, "FRESHWAY SUPERMARKET 3021", "$88.20", False),
            (14, 12, "CORNER BAKERY", "$5.50", False),
            (14, 12, "CORNER BAKERY", "$5.50", False),
            (12, 12, "METRO FUEL 0412", "$74.10", False),
            (10, 12, "PAYMENT - THANK YOU", "$2,000.00", True),
            (9, 12, "ONLINE MARKETPLACE AU", "$15.00", True),
            (8, 12, "STREAMBOX.COM", "$18.99", False),
            (6, 12, "PAPERBARK HOME STORE", "$129.00", False),
            # Already in the November statement, so the preview skips it as a duplicate.
            (2, 11, "STREAMBOX.COM", "$18.99", False),
        ],
    ),
    "statement-2027-01.pdf": (
        "16 Dec 2026 to 15 Jan 2027",
        [
            (20, 12, "LANTERN NOODLE HOUSE", "$42.10", False),
            (3, 1, "FRESHWAY SUPERMARKET 3021", "$93.65", False),
        ],
    ),
}
DESIGN_UNREADABLE_LINE = "18/11/2026  17/11/2026  0000  OVERSEAS TXN FEE   amount unclear"


CAFE = "EXAMPLE CAFE"
# Sixty purchases of $5.50 spread over 2026, more than one page of the transactions list.
CAFE_ROWS: list[Row] = [
    (f"2026-{month:02d}-{day:02d}", CAFE, "5.50") for month in range(1, 11) for day in range(1, 7)
]
# Rows a search for the cafe in 2026 must not reach: other merchants, and a cafe visit in 2025.
NOT_CAFE_2026_ROWS: list[Row] = [
    ("2025-12-20", CAFE, "5.50"),
    ("2026-03-15", "EXAMPLE HARDWARE STORE", "42.00"),
    ("2026-07-15", "EXAMPLE FUEL NORTHTOWN", "72.10"),
    ("2026-11-15", "EXAMPLE SUPERMARKET NORTHTOWN", "84.25"),
]


DINER = "EXAMPLE DINER"
BISTRO = "EXAMPLE BISTRO"
EATING_OUT = "Eating Out & Takeaway"
# PRD 006's example data: August to November 2026.
REPORTING_ROWS: list[Row] = [
    *((f"2026-{m:02d}-05", "WOOLWORTHS 1234 SYDNEY", "200.00") for m in (8, 9, 10, 11)),
    *((f"2026-{m:02d}-10", DINER, "100.00") for m in (8, 9, 10)),
    ("2026-11-10", DINER, "220.00"),
    *((f"2026-{m:02d}-12", CAFE, "50.00") for m in (8, 9, 10)),
    ("2026-11-12", CAFE, "60.00"),
    ("2026-11-20", BISTRO, "80.00"),
]
REPORTING_TAUGHT = {DINER: EATING_OUT, CAFE: EATING_OUT, BISTRO: EATING_OUT}


@dataclass(frozen=True)
class DesignStatements:
    """The statements the design mockups show being imported, not yet imported."""

    new_statements: list[Path]  # readable: December 2026 and January 2027
    scanned: Path  # an image-only PDF


def _design_line(day: int, month: int, description: str, amount: str, credit: bool) -> str:
    year = 2027 if month == 1 else 2026
    transaction = date(year, month, day)
    processed = transaction + timedelta(days=2)
    marker = " CR" if credit else ""
    return (
        f"{processed:%d/%m/%Y}  {transaction:%d/%m/%Y}  0000  {description:<36}"
        f"{amount}{marker}  $1,000.00"
    )


class Builders:
    def __init__(self, site: Site, directory: Path) -> None:
        self.site = site
        self.directory = directory
        self._count = 0

    def _next_name(self) -> str:
        self._count += 1
        return f"seed-{self._count:03d}.pdf"

    def write_rows(self, rows: Sequence[Row], name: str | None = None) -> Path:
        lines = [f"{day}  {description}  {amount}" for day, description, amount in rows]
        return statements.layout_c(self.directory, name or self._next_name(), lines)

    def _design_statement(self, name: str, period: str, lines: Sequence[DesignLine]) -> Path:
        text = [_design_line(*line) for line in lines]
        if name == "statement-2026-12.pdf":
            text.insert(3, DESIGN_UNREADABLE_LINE)
        return statements.layout_a(self.directory, name, text, period=period)

    def seed_design_dataset(self) -> DesignStatements:
        """Start the app (account, login) and import the mockups' earlier statements: three
        statements in two imports. Returns the statements that screens then import by hand."""
        self.site.start()
        written = {
            name: self._design_statement(name, period, lines)
            for name, (period, lines) in {**DESIGN_HISTORY, **DESIGN_NEXT}.items()
        }
        self.import_pdfs(written["statement-2026-09.pdf"], written["statement-2026-10.pdf"])
        self.import_pdfs(written["statement-2026-11.pdf"])
        return DesignStatements(
            new_statements=[written["statement-2026-12.pdf"], written["statement-2027-01.pdf"]],
            scanned=statements.image_only(self.directory, "scanned-statement.pdf"),
        )

    def import_pdfs(self, *paths: Path) -> Preview:
        """Upload and confirm; returns the preview that was confirmed."""
        preview = self.site.upload(*paths)
        self.site.confirm(preview)
        return preview

    def import_rows(
        self, rows: Sequence[Row], *, teach: Mapping[str, str] | None = None
    ) -> Preview:
        """Import ``rows`` as one statement.

        ``teach`` maps a description keyword to a category: after the import the first matching
        transaction is categorised by hand, which creates a learned rule and re-categorises the
        rest, the way a user teaches the app a merchant (PRD F4).
        """
        preview = self.import_pdfs(self.write_rows(rows))
        for keyword, category in (teach or {}).items():
            matches = self.site.transactions(search=keyword)
            self.site.edit_transaction(matches[0], category=category)
        return preview
