"""PRD 005: the Review page is one list that loads 50 more cards as the user nears the end
(ADR-012)."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, Route, expect

from tests.support.browser import log_in_existing
from tests.support.builders import Builders, Row
from tests.support.site import ReviewCardView, Site

PENDING = "pending: F5 continuous Review list"

# 51 single cards, newest first: 50 recent shops, then one older stall on its own.
_SUFFIXES = [f"Q{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"] + [
    f"Z{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVWX"
]
FIFTY_ONE: list[Row] = [("2026-11-20", f"EXAMPLE SHOP {suffix}", "9.00") for suffix in _SUFFIXES]
FIFTY_ONE.append(("2026-11-01", "EXAMPLE CORNER STALL", "8.00"))
STALL = "EXAMPLE CORNER STALL"
CARDS = '[data-testid="review-card"], [data-testid="review-group"]'


def _merchants(cards: list[ReviewCardView]) -> list[str]:
    return [card.merchant for card in cards]


@pytest.mark.skip(reason=PENDING)
def test_f05_the_first_50_cards_are_shown_with_a_link_to_the_rest(
    site: Site, builders: Builders
) -> None:
    """PRD 005: 51 cards are waiting -> the page opens with 50, with no range and no Previous /
    Next; the `To review` count covers all 51; the next load is the 51st, and
    `/review?page=2` keeps working."""
    site.start()
    builders.import_rows(FIFTY_ONE)

    first = site.review_load()

    assert len(first.cards) == 50
    assert first.to_review == "51"
    assert first.next_url is not None
    assert first.next_url.startswith("/review?page=2")
    assert "of 51" not in first.text
    assert "Previous" not in first.text

    second = site.review_load(first.next_url)

    assert _merchants(second.cards) == [STALL]
    assert second.next_url is None
    assert _merchants(site.review_load("/review?page=2").cards) == [STALL]


@pytest.mark.skip(reason=PENDING)
def test_f05_reviewing_before_scrolling_never_skips_or_repeats_a_card(
    site: Site, builders: Builders
) -> None:
    """PRD 005: 51 cards are waiting; mark the first 3 reviewed, then scroll down -> the 51st
    card appears once, and all 48 remaining cards have been shown."""
    site.start()
    builders.import_rows(FIFTY_ONE)
    first = site.review_load()
    assert first.next_url is not None

    for card in first.cards[:3]:
        site.review_update(card.rows[0], reviewed=True, just_this_once=True)
    second = site.review_load(first.next_url)

    shown = _merchants(first.cards[3:]) + _merchants(second.cards)
    assert _merchants(second.cards) == [STALL]
    assert len(shown) == len(set(shown)) == 48
    assert second.to_review == "48"


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING)
def test_f05_scrolling_to_the_end_adds_the_next_cards_in_place(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 005: scrolling to the end adds the 51st card below the others with no button to press;
    what was typed is kept, and a card that leaves does not move the user back to the top."""
    live_site.start()
    Builders(live_site, tmp_path).import_rows(FIFTY_ONE)
    log_in_existing(page)
    page.goto("/review")
    cards = page.locator(CARDS)
    expect(cards).to_have_count(50)
    cards.first.locator("[name=note]").fill("keep me")

    page.get_by_test_id("review-more").scroll_into_view_if_needed()

    expect(cards).to_have_count(51)
    expect(cards.last).to_contain_text(STALL)
    expect(cards.first.locator("[name=note]")).to_have_value("keep me")

    cards.nth(40).get_by_role("button", name="Hide").click()

    expect(cards).to_have_count(50)
    assert page.evaluate("window.scrollY") > 0
    expect(cards.first.locator("[name=note]")).to_have_value("keep me")


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING)
def test_f05_a_failed_load_offers_try_again(page: Page, live_site: Site, tmp_path: Path) -> None:
    """PRD 005: if loading fails, the list says `Couldn't load more` with a **Try again**
    button."""
    live_site.start()
    Builders(live_site, tmp_path).import_rows(FIFTY_ONE)
    log_in_existing(page)
    next_load = re.compile(r"/review\?page=2")

    def drop(route: Route) -> None:
        route.abort()

    page.route(next_load, drop)
    page.goto("/review")
    page.get_by_test_id("review-more").scroll_into_view_if_needed()
    expect(page.get_by_text("Couldn't load more")).to_be_visible()

    page.unroute(next_load)
    page.get_by_role("button", name="Try again").click()

    expect(page.locator(CARDS)).to_have_count(51)
    expect(page.get_by_text("Couldn't load more")).to_have_count(0)
