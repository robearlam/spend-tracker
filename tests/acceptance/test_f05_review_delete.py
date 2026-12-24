"""PRD 005: Delete on the Review page's cards (ADR-012)."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support import statements
from tests.support.browser import log_in_existing
from tests.support.builders import Builders, Row
from tests.support.site import ReviewCardView, Site, TxRow

PENDING = "pending: F5 delete from the Review page"

WINE = "SQ *EXAMPLE WINE CELLARS BRIGHTVALE"
CANT_UNDO = "This can't be undone. Importing the statement again brings it back."


def _import_layout_a(site: Site, directory: Path) -> Path:
    site.start()
    path = statements.layout_a(directory, "november.pdf")
    site.confirm(site.upload(path))
    return path


def _cards(site: Site) -> list[ReviewCardView]:
    return [card for page in site.review_pages() for card in page]


def _providore(site: Site) -> ReviewCardView:
    return next(card for card in _cards(site) if "PROVIDORE" in card.merchant)


def _wine(site: Site) -> TxRow:
    return next(item for item in site.review_items() if item.description == WINE)


def _descriptions(site: Site) -> list[str]:
    return [item.description for item in site.review_items()]


@pytest.mark.skip(reason=PENDING)
def test_f05_delete_on_a_single_card(site: Site, tmp_path: Path) -> None:
    """PRD 005: press Delete on the $55.35 purchase and confirm -> the card leaves, the badge
    falls by 1, November 2026 spend goes from $93.35 to $38.00, a toast confirms it without
    Undo, and no rule is created."""
    _import_layout_a(site, tmp_path)
    badge = site.review_count()
    assert site.dashboard("2026-11").total == "$93.35"

    toast = site.review_confirm_delete(site.review_ask_delete(_wine(site)))

    assert f"Deleted · {WINE}, $55.35" in toast
    assert "Undo" not in toast
    assert WINE not in _descriptions(site)
    assert WINE not in [row.description for row in site.transactions()]
    assert site.review_count() == badge - 1
    assert site.dashboard("2026-11").total == "$38.00"
    assert [rule for rule in site.rules() if rule.source == "Yours"] == []


@pytest.mark.skip(reason=PENDING)
def test_f05_delete_asks_first_and_cancel_changes_nothing(site: Site, tmp_path: Path) -> None:
    """PRD 005: press Delete, then Cancel -> nothing changes. The question for one transaction is
    the existing delete question; for a group, `Delete all 2 transactions from ...?`."""
    _import_layout_a(site, tmp_path)
    before = _descriptions(site)
    badge = site.review_count()
    group = _providore(site)

    one = site.review_ask_delete(_wine(site))
    all_of_group = site.review_ask_delete_all(group.rows[0])

    assert WINE in one.text
    assert "$55.35" in one.text
    assert CANT_UNDO in one.text
    assert f"Delete all 2 transactions from {group.merchant}?" in all_of_group.text
    assert one.cancel_url is not None
    assert one.cancel_url.startswith("/review")
    assert _descriptions(site) == before
    assert site.review_count() == badge
    assert site.dashboard("2026-11").total == "$93.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_delete_one_row_of_a_group_leaves_a_single_card(site: Site, tmp_path: Path) -> None:
    """PRD 005: press Delete on the $38.00 providore row and confirm -> a single card for $13.00
    is left."""
    _import_layout_a(site, tmp_path)
    group = _providore(site)
    assert [row.amount for row in group.rows] == ["$13.00", "$38.00"]
    badge = site.review_count()

    site.review_confirm_delete(site.review_ask_delete(group.rows[1]))

    card = _providore(site)
    assert not card.grouped
    assert [row.amount for row in card.rows] == ["$13.00"]
    assert site.review_count() == badge - 1
    assert site.dashboard("2026-11").total == "$55.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_delete_all_on_a_group(site: Site, tmp_path: Path) -> None:
    """PRD 005: press Delete all on the providore group and confirm -> the card leaves, the badge
    falls by 2 and November 2026 spend falls by $51.00."""
    _import_layout_a(site, tmp_path)
    group = _providore(site)
    badge = site.review_count()

    site.review_confirm_delete(site.review_ask_delete_all(group.rows[0]))

    assert not any("PROVIDORE" in card.merchant for card in _cards(site))
    assert not [row for row in site.transactions() if "PROVIDORE" in row.description]
    assert site.review_count() == badge - 2
    assert site.dashboard("2026-11").total == "$42.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_importing_again_brings_a_deleted_transaction_back(site: Site, tmp_path: Path) -> None:
    """PRD 005: after deleting the $55.35 purchase, import the same statement again ->
    `1 to import`, 6 duplicates."""
    path = _import_layout_a(site, tmp_path)
    site.review_confirm_delete(site.review_ask_delete(_wine(site)))

    again = site.upload(path)

    assert "1 to import" in again.text
    assert [row.description for row in again.to_import] == [WINE]
    assert len(again.duplicates) == 6


@pytest.mark.skip(reason=PENDING)
def test_f05_deleting_before_scrolling_never_skips_a_card(site: Site, builders: Builders) -> None:
    """PRD 005: reviewing, hiding or deleting cards before scrolling on never causes a later card
    to be skipped or shown twice."""
    site.start()
    rows: list[Row] = [
        ("2026-11-20", f"EXAMPLE SHOP {first}{second}", "9.00")
        for first in "QZ"
        for second in "ABCDEFGHIJKLMNOPQRSTUVWXY"
    ]
    rows.append(("2026-11-01", "EXAMPLE CORNER STALL", "8.00"))
    builders.import_rows(rows)
    first_load = site.review_load()
    assert first_load.next_url is not None

    for card in first_load.cards[:2]:
        site.review_confirm_delete(site.review_ask_delete(card.rows[0]))
    second_load = site.review_load(first_load.next_url)

    assert [card.merchant for card in second_load.cards] == ["EXAMPLE CORNER STALL"]
    assert second_load.to_review == "49"


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING)
def test_f05_the_delete_question_can_be_cancelled_or_confirmed_in_place(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 005: Cancel changes nothing; after confirming, the card leaves the list."""
    _import_layout_a(live_site, tmp_path)
    log_in_existing(page)
    page.goto("/review")
    cards = page.locator('[data-testid="review-card"], [data-testid="review-group"]')
    wine = cards.filter(has_text=WINE)
    before = cards.count()
    dialog = page.get_by_role("dialog")

    wine.get_by_test_id("review-delete").click()
    dialog.get_by_role("link", name="Cancel").click()

    expect(dialog).to_have_count(0)
    expect(cards).to_have_count(before)

    wine.get_by_test_id("review-delete").click()
    dialog.get_by_role("button", name="Delete").click()

    expect(cards).to_have_count(before - 1)
    expect(wine).to_have_count(0)
    expect(dialog).to_have_count(0)
    expect(page.get_by_text(f"Deleted · {WINE}, $55.35")).to_be_visible()
