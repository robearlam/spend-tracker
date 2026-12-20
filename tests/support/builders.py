"""Test data through the product's own front door: generated statement PDFs, really imported.

Nothing here inserts rows by hand. ``import_rows`` writes a Layout C statement (ISO dates, one
amount per line, credits with a leading minus), uploads it and confirms the import, exactly as a
user would. Fictional merchants only.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

from tests.support import statements
from tests.support.site import Preview, Site

Row = tuple[str, str, str]  # (ISO date, description as printed, amount such as "54.20" or "-15.00")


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
