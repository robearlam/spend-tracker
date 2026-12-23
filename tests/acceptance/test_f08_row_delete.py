"""PRD 005: deleting a transaction from its row on the Transactions page (ADR-013)."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import CAFE_ROWS, NOT_CAFE_2026_ROWS, Builders
from tests.support.site import ListView, Site, TxRow

PENDING = "pending: F8 quick delete on a transaction row"

CARAVAN = "EXAMPLE CARAVAN PARK BRIGHTVALE"


def _november(site: Site, directory: Path) -> ListView:
    site.start()
    site.confirm(site.upload(statements.layout_a(directory, "november.pdf")))
    return site.list_view("/transactions?month=2026-11")


def _caravan(view: ListView) -> TxRow:
    return next(row for row in view.rows if row.description == CARAVAN)


@pytest.mark.skip(reason=PENDING)
def test_f08_delete_from_the_row_stays_on_the_month(site: Site, tmp_path: Path) -> None:
    """PRD 005: press delete on the $2.00 caravan park row and confirm -> the row is gone, the
    list shows 5 transactions and spend $91.35, still in November 2026."""
    view = _november(site, tmp_path)

    question = site.ask_row_delete(view, _caravan(view))

    assert CARAVAN in question.text
    assert "01/11/2026" in question.text
    assert "$2.00" in question.text

    after = site.confirm_delete(question)

    assert after.label == "November 2026"
    assert after.summary == "5 transactions · spend $91.35"
    assert CARAVAN not in [row.description for row in after.rows]


@pytest.mark.skip(reason=PENDING)
def test_f08_cancel_keeps_the_row(site: Site, tmp_path: Path) -> None:
    """PRD 005: press delete, then Cancel -> the row is still there."""
    view = _november(site, tmp_path)

    question = site.ask_row_delete(view, _caravan(view))

    assert question.cancel_url == view.path
    back = site.list_view(question.cancel_url)
    assert [row.id for row in back.rows] == [row.id for row in view.rows]


@pytest.mark.skip(reason=PENDING)
def test_f08_delete_returns_to_the_same_timeframe_filters_and_page(
    site: Site, builders: Builders
) -> None:
    """PRD 005: after deleting, the user is back on the same timeframe, filters and page."""
    site.start()
    builders.import_rows(CAFE_ROWS + NOT_CAFE_2026_ROWS)
    first = site.list_view("/transactions?year=2026&q=EXAMPLE+CAFE")
    second = site.list_view(f"{first.path}&page=2")
    assert len(second.rows) == 10

    after = site.confirm_delete(site.ask_row_delete(second, second.rows[0]))

    assert after.label == "2026"
    assert after.summary == "59 transactions · spend $324.50"
    assert len(after.rows) == 9
    assert second.rows[0].id not in [row.id for row in after.rows]
