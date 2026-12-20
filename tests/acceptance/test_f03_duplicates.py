"""PRD Feature 3: duplicate detection."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.site import Site

PENDING = "pending: F3 duplicate detection"


@pytest.mark.skip(reason=PENDING)
def test_f03_importing_the_same_statement_twice_adds_nothing(site: Site, tmp_path: Path) -> None:
    """PRD F3: import the fixture statement, then again -> `0 to import`, all duplicates."""
    site.start()
    path = statements.layout_a(tmp_path, "november.pdf")
    site.confirm(site.upload(path))
    second = site.upload(path)
    assert "0 to import" in second.text
    assert second.to_import == []
    assert len(second.duplicates) == 7
    assert len(site.transactions("2026-11")) == 6  # nothing was added (one purchase is October's)


@pytest.mark.skip(reason=PENDING)
def test_f03_identical_purchases_on_the_same_day_are_both_kept(site: Site, tmp_path: Path) -> None:
    """PRD F3: two `01/11/2026 SQ *EXAMPLE CAFE 5.50` rows -> both imported; re-import -> 0 new."""
    site.start()
    lines = ["01/11/2026  SQ *EXAMPLE CAFE  5.50", "01/11/2026  SQ *EXAMPLE CAFE  5.50"]
    path = statements.layout_c(tmp_path, "cafe.pdf", lines)
    first = site.upload(path)
    assert len(first.to_import) == 2
    site.confirm(first)
    assert len(site.transactions("2026-11", search="EXAMPLE CAFE")) == 2
    second = site.upload(path)
    assert "0 to import" in second.text
    assert len(second.duplicates) == 2
