"""PRD 005: assigning a category to many transactions, or deleting them, at once (ADR-013)."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support import statements
from tests.support.browser import log_in_existing
from tests.support.builders import CAFE, CAFE_ROWS, NOT_CAFE_2026_ROWS, Builders
from tests.support.site import ListView, Site, TxRow

PENDING_CATEGORY = "pending: F8 bulk category changes"
PENDING_DELETE = "pending: F8 bulk delete"

EATING_OUT = "Eating Out & Takeaway"
CAFE_YEAR = "/transactions?year=2026&q=EXAMPLE+CAFE"
CANT_UNDO = "This can't be undone. Importing their statements again brings them back."


def _november(site: Site, directory: Path) -> ListView:
    site.start()
    site.confirm(site.upload(statements.layout_a(directory, "november.pdf")))
    return site.list_view("/transactions?month=2026-11")


def _amounts(view: ListView, *amounts: str) -> list[TxRow]:
    return [next(row for row in view.rows if row.amount == amount) for amount in amounts]


def _everything(site: Site) -> dict[str, tuple[str, str, str]]:
    return {row.id: (row.iso_date, row.description, row.category) for row in site.transactions()}


def _others(site: Site) -> dict[str, tuple[str, str, str]]:
    """Every transaction a search for the cafe in 2026 does not reach."""
    return {
        key: value
        for key, value in _everything(site).items()
        if not (value[0].startswith("2026") and value[1] == CAFE)
    }


@pytest.mark.skip(reason=PENDING_CATEGORY)
def test_f08_assigning_a_category_to_selected_rows_teaches_nothing(
    site: Site, tmp_path: Path
) -> None:
    """PRD 005: select both providore rows, choose Groceries and Apply -> both are Groceries, no
    learned rule exists, and both have left the Review page."""
    view = _november(site, tmp_path)

    after = site.bulk_apply(view, _amounts(view, "$13.00", "$38.00"), "Groceries")

    assert after.label == "November 2026"
    assert [row.category for row in _amounts(after, "$13.00", "$38.00")] == ["Groceries"] * 2
    assert [rule for rule in site.rules() if rule.source == "Yours"] == []
    assert not [item for item in site.review_items() if "PROVIDORE" in item.description]


@pytest.mark.skip(reason=PENDING_CATEGORY)
def test_f08_repayments_are_skipped_and_the_message_says_so(site: Site, tmp_path: Path) -> None:
    """PRD 005: the $15.00 refund, the $2.00 purchase and the $1,000.00 repayment to Shopping ->
    `2 transactions moved to Shopping. 1 repayment skipped.`"""
    view = _november(site, tmp_path)
    chosen = [row for row in view.rows if row.kind in ("Refund", "Repayment")]
    chosen += _amounts(view, "$2.00")
    assert len(chosen) == 3

    after = site.bulk_apply(view, chosen, "Shopping")

    assert "2 transactions moved to Shopping. 1 repayment skipped." in after.text
    categories = {row.id: row.category for row in after.rows}
    before = {row.id: row.category for row in view.rows}
    for row in chosen:
        expected = before[row.id] if row.kind == "Repayment" else "Shopping"
        assert categories[row.id] == expected


@pytest.mark.skip(reason=PENDING_CATEGORY)
def test_f08_a_bulk_change_happens_completely_or_not_at_all(site: Site, tmp_path: Path) -> None:
    """PRD 005: a selection holding a transaction that has since gone changes nothing."""
    view = _november(site, tmp_path)
    kept, gone = _amounts(view, "$13.00", "$38.00")
    site.delete_transaction(gone)

    site.bulk_apply(view, [kept, gone], "Groceries")

    [still] = _amounts(site.list_view("/transactions?month=2026-11"), "$13.00")
    assert still.category == kept.category


@pytest.mark.skip(reason=PENDING_DELETE)
def test_f08_deleting_selected_rows_asks_once(site: Site, tmp_path: Path) -> None:
    """PRD 005: select the $13.00 and $38.00 rows, press Delete and confirm -> both are gone and
    November 2026 spend is $42.35. Until confirmed nothing is deleted."""
    view = _november(site, tmp_path)

    question = site.bulk_ask_delete(view, _amounts(view, "$13.00", "$38.00"))

    assert "Delete 2 transactions?" in question.text
    assert CANT_UNDO in question.text
    assert question.cancel_url == view.path
    assert len(site.list_view(view.path).rows) == 6

    after = site.confirm_delete(question)

    assert after.label == "November 2026"
    assert after.summary == "4 transactions · spend $42.35"
    assert site.dashboard("2026-11").total == "$42.35"


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING_CATEGORY)
def test_f08_the_header_checkbox_selects_the_page_and_clear_removes_it(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 005: tick the header checkbox in November 2026 -> `6 selected`; press Clear ->
    nothing is selected and the bar is gone."""
    _november(live_site, tmp_path)
    log_in_existing(page)
    page.goto("/transactions?month=2026-11")
    bar = page.get_by_test_id("bulk-bar")
    expect(bar).to_be_hidden()

    page.get_by_test_id("select-all").check()

    expect(page.get_by_test_id("bulk-count")).to_have_text("6 selected")
    expect(page.get_by_test_id("bulk-select-matching")).to_be_hidden()

    bar.get_by_role("button", name="Clear").click()

    expect(bar).to_be_hidden()
    expect(page.locator("input[name=ids]:checked")).to_have_count(0)


def _select_all_sixty(page: Page) -> None:
    page.goto(CAFE_YEAR)
    page.get_by_test_id("select-all").check()
    expect(page.get_by_test_id("bulk-count")).to_have_text("50 selected")

    page.get_by_role("button", name="Select all 60 matching transactions").click()

    expect(page.get_by_test_id("bulk-count")).to_have_text("60 selected")


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING_CATEGORY)
def test_f08_select_all_matching_assigns_a_category_across_pages(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 005: year 2026, search `EXAMPLE CAFE`, select all 60 matching, choose Eating Out &
    Takeaway and Apply -> all 60 have it, on both pages, and no other transaction has changed."""
    live_site.start()
    Builders(live_site, tmp_path).import_rows(CAFE_ROWS + NOT_CAFE_2026_ROWS)
    others = _others(live_site)
    log_in_existing(page)
    _select_all_sixty(page)
    bar = page.get_by_test_id("bulk-bar")

    bar.locator("select[name=bulk_category]").select_option(label=EATING_OUT)
    bar.get_by_role("button", name="Apply").click()

    expect(page.get_by_text(f"60 transactions moved to {EATING_OUT}.")).to_be_visible()
    cafes = [row for row in live_site.transactions(search=CAFE) if row.iso_date.startswith("2026")]
    assert [row.category for row in cafes] == [EATING_OUT] * 60
    assert _others(live_site) == others


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING_DELETE)
def test_f08_select_all_matching_deletes_only_what_matches(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 005: the same selection, then Delete -> `Delete 60 transactions?`; after confirming,
    all 60 are gone and every other transaction is still there."""
    live_site.start()
    Builders(live_site, tmp_path).import_rows(CAFE_ROWS + NOT_CAFE_2026_ROWS)
    others = _others(live_site)
    log_in_existing(page)
    _select_all_sixty(page)

    page.get_by_test_id("bulk-bar").get_by_role("button", name="Delete").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("Delete 60 transactions?")
    dialog.get_by_role("button", name="Delete").click()

    expect(page.get_by_test_id("summary")).to_contain_text("0 transactions")
    assert _everything(live_site) == others
