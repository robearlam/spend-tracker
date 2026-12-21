"""The Review page, the nav badge and the import-done flag card, through the real app."""

import re

import pytest
from fastapi import FastAPI
from sqlalchemy import update

from spend_tracker.db.models import Transaction
from tests.support.builders import Builders
from tests.support.html import elements_with_testid, link_href, rel_href, visible_text
from tests.support.site import Site

UNKNOWN = [
    ("2026-11-03", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-05", "GADGET HUT 77", "12.50"),
    ("2026-11-09", "BOLT AND NUT CO", "8.20"),
]
CATEGORISED = ("2026-11-02", "WOOLWORTHS 1234 SYDNEY", "15.10")


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


def _badges(html: str) -> list[str]:
    return [element.text for element in elements_with_testid(html, "review-count")]


def _mark_all_reviewed(site: Site) -> None:
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        session.execute(update(Transaction).values(reviewed=True))
        session.commit()


def test_logged_out_visitors_are_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/review")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_page_lists_cards_and_the_badge_matches(started: Site, builders: Builders) -> None:
    builders.import_rows([*UNKNOWN, CATEGORISED])

    response = started.client.get("/review")
    cards = elements_with_testid(response.text, "review-card")

    assert [card.child_text("description") for card in cards] == [
        "BOLT AND NUT CO",
        "GADGET HUT 77",
        "ACME WIDGETS PTY",
    ]
    first = cards[2]
    assert first.child_text("amount") == "$45.00"
    assert first.child_text("kind") == "Purchase"
    assert first.child_text("category") == "Other"
    assert first.times == [("2026-11-03", "03/11/2026")]
    assert [e.text for e in first.nested if e.testid == "review-reason"] == ["Couldn't categorise"]
    assert set(_badges(response.text)) == {"3"}
    assert 'aria-label="Review, 3 to review"' in response.text
    assert started.review_count() == len(cards)


def test_the_badge_shows_on_other_pages_and_is_hidden_at_zero(
    started: Site, builders: Builders
) -> None:
    assert _badges(started.client.get("/transactions").text) == []

    builders.import_rows(UNKNOWN)

    for path in ("/dashboard", "/transactions", "/import", "/settings"):
        assert set(_badges(started.client.get(path).text)) == {"3"}, path
    html = started.client.get("/dashboard").text
    assert len(_badges(html)) == 3  # sidebar, phone top bar and drawer


def test_the_empty_state_says_all_caught_up(started: Site) -> None:
    text = visible_text(started.client.get("/review").text)

    assert "All caught up" in text
    assert (
        "Nothing needs reviewing. When you import a statement, any unusual or unrecognised "
        "payments will show up here." in text
    )
    assert link_href(started.client.get("/review").text, "Back to dashboard") == "/dashboard"


def test_reviewed_rows_leave_the_page_and_the_badge(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)

    _mark_all_reviewed(started)

    assert started.review_items() == []
    assert started.review_count() == 0
    assert "All caught up" in visible_text(started.client.get("/review").text)


def test_deleting_the_import_clears_its_flags(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    [record] = started.import_history()

    started.delete_import(record)

    assert started.review_items() == []
    assert started.review_count() == 0


def test_deleting_one_transaction_removes_its_card(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    target = next(i for i in started.review_items() if i.description == "GADGET HUT 77")

    started.delete_transaction(target)

    assert [i.description for i in started.review_items()] == [
        "BOLT AND NUT CO",
        "ACME WIDGETS PTY",
    ]
    assert started.review_count() == 2


def test_the_list_pages_at_fifty_with_prev_and_next_links(
    started: Site, builders: Builders
) -> None:
    rows = [
        (f"2026-11-{1 + index % 28:02d}", f"UNKNOWN SHOP {index:03d}", "5.00")
        for index in range(51)
    ]
    builders.import_rows(rows)

    first = started.client.get("/review")
    assert len(elements_with_testid(first.text, "review-card")) == 50
    assert rel_href(first.text, "prev") is None
    next_url = rel_href(first.text, "next")
    assert next_url == "/review?page=2"

    second = started.client.get(next_url)
    assert len(elements_with_testid(second.text, "review-card")) == 1
    assert rel_href(second.text, "prev") == "/review"
    assert rel_href(second.text, "next") is None
    assert len(started.review_items()) == 51


def test_a_bad_page_number_shows_the_first_page(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)

    response = started.client.get("/review?page=abc")

    assert response.status_code == 200
    assert len(elements_with_testid(response.text, "review-card")) == 3


def test_the_done_page_shows_the_flag_card(started: Site, builders: Builders) -> None:
    builders.import_rows([*UNKNOWN[:2], CATEGORISED])
    [record] = started.import_history()

    html = started.client.get(f"/import/done/{record.id}").text
    text = visible_text(html)

    assert "2 transactions flagged" in text
    assert [e.text for e in elements_with_testid(html, "flag-line")] == [
        "2 couldn't be categorised"
    ]
    assert link_href(html, "Review now") == "/review"
    assert "Nothing unusual" not in text


def test_the_done_page_says_nothing_unusual_without_flags(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([CATEGORISED])
    [record] = started.import_history()

    text = visible_text(started.client.get(f"/import/done/{record.id}").text)

    assert "Nothing unusual" in text
    assert "flagged" not in text
    assert link_href(started.client.get(f"/import/done/{record.id}").text, "Review now") is None


def test_one_flagged_row_reads_in_the_singular(started: Site, builders: Builders) -> None:
    builders.import_rows([UNKNOWN[0]])
    [record] = started.import_history()

    text = visible_text(started.client.get(f"/import/done/{record.id}").text)

    assert re.search(r"1 transaction flagged", text)
