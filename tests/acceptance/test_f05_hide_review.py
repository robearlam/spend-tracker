"""PRD 004: Hide on the Review page's cards, with Undo (ADR-011, ADR-009 amendment)."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.site import ReviewCardView, Site, TxRow

PENDING = "pending: F5 hide from the Review page"

WINE = "SQ *EXAMPLE WINE CELLARS BRIGHTVALE"


def _import_layout_a(site: Site, directory: Path) -> None:
    site.start()
    site.confirm(site.upload(statements.layout_a(directory, "november.pdf")))


def _cards(site: Site) -> list[ReviewCardView]:
    return [card for page in site.review_pages() for card in page]


def _providore(site: Site) -> ReviewCardView:
    return next(card for card in _cards(site) if "PROVIDORE" in card.merchant)


def _wine(site: Site) -> TxRow:
    return next(item for item in site.review_items() if item.description == WINE)


def _descriptions(site: Site) -> list[str]:
    return [item.description for item in site.review_items()]


@pytest.mark.skip(reason=PENDING)
def test_f05_hide_on_a_single_card(site: Site, tmp_path: Path) -> None:
    """PRD 004: press Hide on the $55.35 purchase -> the card leaves, the badge falls by 1, no
    rule is created, and November 2026 spend goes from $93.35 to $38.00."""
    _import_layout_a(site, tmp_path)
    badge = site.review_count()
    assert site.dashboard("2026-11").total == "$93.35"

    toast = site.review_hide(_wine(site))

    assert f"Hidden · {WINE}, $55.35" in toast.text
    assert WINE not in _descriptions(site)
    assert site.review_count() == badge - 1
    assert [rule for rule in site.rules() if rule.source == "Yours"] == []
    assert site.dashboard("2026-11").total == "$38.00"


@pytest.mark.skip(reason=PENDING)
def test_f05_undo_after_hide_puts_the_card_back(site: Site, tmp_path: Path) -> None:
    """PRD 004: press Undo on the toast -> the card is back and November 2026 spend is $93.35."""
    _import_layout_a(site, tmp_path)
    before = _descriptions(site)
    badge = site.review_count()

    site.review_hide_undo(site.review_hide(_wine(site)))

    assert _descriptions(site) == before
    assert site.review_count() == badge
    assert site.dashboard("2026-11").total == "$93.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_hide_one_row_of_a_group_leaves_a_single_card(site: Site, tmp_path: Path) -> None:
    """PRD 004: the providore group holds $13.00 and $38.00; press Hide on the $38.00 row -> a
    single card for $13.00 is left and November 2026 spend falls by $38.00."""
    _import_layout_a(site, tmp_path)
    group = _providore(site)
    assert group.grouped
    assert [row.amount for row in group.rows] == ["$13.00", "$38.00"]
    badge = site.review_count()

    site.review_hide(group.rows[1])

    card = _providore(site)
    assert not card.grouped
    assert [row.amount for row in card.rows] == ["$13.00"]
    assert site.review_count() == badge - 1
    assert site.dashboard("2026-11").total == "$55.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_hide_all_on_a_group(site: Site, tmp_path: Path) -> None:
    """PRD 004: press Hide all on the providore group -> the whole card leaves, the badge falls by
    2 and November 2026 spend falls by $51.00."""
    _import_layout_a(site, tmp_path)
    group = _providore(site)
    badge = site.review_count()

    toast = site.review_hide_all(group.rows[0])

    assert f"Hidden · {group.merchant}, 2 transactions, $51.00" in toast.text
    assert not any("PROVIDORE" in card.merchant for card in _cards(site))
    assert site.review_count() == badge - 2
    assert site.dashboard("2026-11").total == "$42.35"


@pytest.mark.skip(reason=PENDING)
def test_f05_undo_unhides_exactly_what_was_just_hidden(site: Site, tmp_path: Path) -> None:
    """PRD 004: Undo unhides what that press hid, not what was hidden before it."""
    _import_layout_a(site, tmp_path)
    site.review_hide(_wine(site))

    site.review_hide_undo(site.review_hide_all(_providore(site).rows[0]))

    assert [row.amount for row in _providore(site).rows] == ["$13.00", "$38.00"]
    assert WINE not in _descriptions(site)
    assert site.dashboard("2026-11").total == "$38.00"
