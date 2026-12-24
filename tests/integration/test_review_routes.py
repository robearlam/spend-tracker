"""The Review page, the nav badge and the import-done flag card, through the real app."""

import json
import re
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from httpx import Response
from sqlalchemy import update

from spend_tracker.db.models import Flag, Transaction
from tests.support.builders import Builders
from tests.support.html import (
    element_ids,
    elements_with_testid,
    form_by_action,
    form_value,
    link_href,
    rel_href,
    select_options,
    tag_attribute,
    visible_text,
)
from tests.support.site import Site, TxRow
from tests.support.starter import starter

GROCER_KEYWORD = starter("groceries").keyword  # a shipped starter rule

UNKNOWN = [
    ("2026-11-03", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-05", "GADGET HUT 77", "12.50"),
    ("2026-11-09", "BOLT AND NUT CO", "8.20"),
]
CATEGORISED = ("2026-11-02", f"{GROCER_KEYWORD} 1234 SYDNEY", "15.10")

# Letter suffixes that keep merchants apart (a number would be cut off, merging them into one card).
SUFFIXES = [f"{first}{letter}" for first in "QZ" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
# Enough for three loads: 101 distinct suffixes.
MANY = [f"{first}{letter}" for first in "JQXZ" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"][:101]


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


def test_a_card_shows_every_reason_it_was_flagged_for(started: Site, builders: Builders) -> None:
    builders.import_rows(
        [(f"2026-{month:02d}-10", "EXAMPLE GROCER 1234 SYDNEY", "50.00") for month in range(1, 6)],
        teach={"EXAMPLE GROCER": "Groceries"},
    )
    builders.import_rows([("2026-06-12", "EXAMPLE APPLIANCE CENTRE", "400.00")])

    [card] = elements_with_testid(started.client.get("/review").text, "review-card")

    assert sorted(e.text for e in card.nested if e.testid == "review-reason") == [
        "Couldn't categorise",
        "First payment to this merchant, over $150",
    ]


def test_a_card_lists_the_unusual_amount_and_the_price_change_chips(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [
            (f"2026-{month:02d}-05", "EXAMPLE STREAMING 1234 SYDNEY", "16.99")
            for month in range(1, 7)
        ],
        teach={"EXAMPLE STREAMING": "Groceries"},
    )
    builders.import_rows([("2026-07-05", "EXAMPLE STREAMING 1234 SYDNEY", "90.00")])

    [card] = elements_with_testid(started.client.get("/review").text, "review-card")

    assert [e.text for e in card.nested if e.testid == "review-reason"] == [
        "3\u00d7 your usual Groceries spend",
        "Recurring payment increased 430%",
    ]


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


def test_the_list_loads_fifty_and_links_to_the_cards_below_the_last(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(_fifty_one())

    first = started.client.get("/review")
    cards = elements_with_testid(first.text, "review-card")
    assert len(cards) == 50
    assert rel_href(first.text, "prev") is None
    next_url = rel_href(first.text, "next")
    last_day = cards[-1].times[0][0]
    assert next_url == f"/review?page=2&after={last_day}.{cards[-1].attrs['data-id']}"

    second = started.client.get(next_url)
    assert len(elements_with_testid(second.text, "review-card")) == 1
    assert rel_href(second.text, "next") is None
    assert len(started.review_items()) == 51


def _next_load(site: Site, url: str) -> Response:
    """A next load as htmx asks for it."""
    response: Response = site.client.get(
        url, headers={**HTMX, "HX-Target": "review-more"}, follow_redirects=False
    )
    return response


def test_a_next_load_over_htmx_is_only_the_cards_and_the_link_onward(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [(f"2026-11-{1 + i % 28:02d}", f"UNKNOWN SHOP {s}", "5.00") for i, s in enumerate(MANY)]
    )
    first_url = rel_href(started.client.get("/review").text, "next")
    assert first_url is not None

    middle = _next_load(started, first_url)
    second_url = rel_href(middle.text, "next")
    assert second_url is not None
    last = _next_load(started, second_url)

    assert "<html" not in middle.text
    assert "<section" not in middle.text
    assert len(elements_with_testid(middle.text, "review-card")) == 50
    assert second_url.startswith("/review?page=3&after=")
    assert len(elements_with_testid(last.text, "review-card")) == 1
    assert elements_with_testid(last.text, "review-more") == []
    assert form_value(middle.text, "page") == "2"


def test_a_next_load_when_logged_out_redirects_the_whole_page(site: Site) -> None:
    site.create_account()

    response = _next_load(site, "/review?page=2&after=2026-11-01.5")

    assert response.headers["HX-Redirect"] == "/login"


@pytest.mark.parametrize(
    "after",
    ["abc", "2026-13-01.5", "2026-11-01", "2026-11-01.", "2026-11-01." + "9" * 19],
)
def test_an_unusable_position_is_ignored(started: Site, builders: Builders, after: str) -> None:
    builders.import_rows(_fifty_one())

    response = started.client.get(f"/review?page=2&after={after}")

    assert response.status_code == 200
    assert len(elements_with_testid(response.text, "review-card")) == 1


def test_the_link_is_the_last_thing_in_the_list_and_every_card_has_a_key(
    started: Site, builders: Builders
) -> None:
    pair = [  # newer than every shop, so its group is the first card
        ("2026-11-29", "ACME WIDGETS PTY", "45.00"),
        ("2026-11-29", "ACME WIDGETS PTY", "12.50"),
    ]
    builders.import_rows([*pair, *_fifty_one()])

    html = started.client.get("/review").text

    section = html.split('aria-label="Payments to review">')[1].split("</section>")[0]
    assert section[section.rindex("</article>") :].count(' id="review-more"') == 1
    assert section.rstrip().endswith("</div>\n</div>")
    assert html.count('rel="next"') == 1
    keys = re.findall(r'data-card-key="([0-9a-f]{16})"', html)
    assert len(keys) == len(set(keys)) == 50
    assert f'id="review-group-{keys[0]}"' in html
    assert "review-pager" not in html
    assert elements_with_testid(html, "range") == []
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def test_an_address_with_nothing_below_it_offers_a_reload(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)

    empty = started.client.get("/review?page=2&after=2000-01-01.1").text

    [note] = elements_with_testid(empty, "reload-note")
    assert "hidden" not in note.attrs
    assert link_href(empty, "Reload") == "/review"
    assert "All caught up" not in visible_text(empty)
    [hidden_note] = elements_with_testid(started.client.get("/review").text, "reload-note")
    assert "hidden" in hidden_note.attrs


def test_a_group_that_loses_its_newest_member_is_sent_again_with_the_same_key(
    started: Site, builders: Builders
) -> None:
    newer = [("2026-11-28", f"UNKNOWN SHOP {suffix}", "5.00") for suffix in SUFFIXES[:49]]
    pair = [
        ("2026-11-20", "ACME WIDGETS PTY", "45.00"),
        ("2026-11-02", "ACME WIDGETS PTY", "12.50"),
    ]
    builders.import_rows([*newer, *pair, ("2026-11-10", "BOLT AND NUT CO", "8.20")])
    first = started.client.get("/review").text
    [group] = elements_with_testid(first, "review-group")
    next_url = rel_href(first, "next")
    assert next_url is not None
    newest = next(i for i in started.review_items() if i.amount == "$45.00")

    _post(started, f"/review/{newest.id}", {"reviewed": "1"}, htmx=True)
    second = _next_load(started, next_url).text

    again = elements_with_testid(second, "review-card")
    assert [card.child_text("description") for card in again] == [
        "BOLT AND NUT CO",
        "ACME WIDGETS PTY",
    ]
    assert again[1].attrs["data-card-key"] == group.attrs["data-card-key"]


def test_a_keyword_rule_answers_for_the_cards_of_every_load(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [
            *[("2026-11-20", f"ACME WIDGETS {suffix}", "5.00") for suffix in SUFFIXES[:50]],
            ("2026-10-02", "ACME WIDGETS DEPOT", "45.00"),
            ("2026-10-01", "BOLT AND NUT CO", "8.20"),
        ]
    )
    first = started.review_items()[0]

    response = _teach(started, first, rule_keyword="ACME")

    assert response.text.count('hx-swap-oob="delete"') == 50  # 49 on the first load, 1 beyond
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 1}}
    assert 'id="review-list"' not in response.text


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


# -- the card's actions --------------------------------------------------------------------------

HTMX = {"HX-Request": "true"}


def _token(site: Site) -> str:
    return form_value(site.client.get("/dashboard").text, "csrf_token")


def _post(
    site: Site,
    path: str,
    data: dict[str, str] | None = None,
    *,
    htmx: bool = False,
    token: bool = True,
) -> Response:
    fields = dict(data or {})
    if token:
        fields["csrf_token"] = _token(site)
    response: Response = site.client.post(
        path, data=fields, headers=HTMX if htmx else None, follow_redirects=False
    )
    return response


def _card(site: Site, description: str) -> TxRow:
    return next(i for i in site.review_items() if i.description == description)


def _category_value(site: Site, name: str) -> str:
    html = site.client.get("/review").text
    return next(value for value, label, _ in select_options(html, "category_id") if label == name)


def test_the_card_carries_a_form_with_unique_ids(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    html = started.client.get("/review").text

    ids = element_ids(html)
    cards = started.review_items()

    for card in cards:
        assert {f"category-{card.id}", f"note-{card.id}", f"review-card-{card.id}"} <= ids
        fields = form_by_action(html, f"/review/{card.id}")
        assert fields["rule_keyword"] == card.merchant
        assert fields["remember_rule"] == "on"
    assert html.count('id="category-') == len(cards)
    assert "data-rule-offer" in html
    assert 'aria-label="Merchant or keyword to match"' in html


def test_the_review_pages_have_no_inline_styles_or_scripts(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)

    html = started.client.get("/review").text

    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")
    assert 'id="toasts"' in html


@pytest.mark.parametrize("path", ["/review/1", "/review/1/undo"])
def test_the_actions_need_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(path, data={"csrf_token": token}, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", ["/review/1", "/review/1/undo"])
def test_the_actions_need_a_csrf_token(started: Site, builders: Builders, path: str) -> None:
    builders.import_rows(UNKNOWN)

    assert _post(started, path, token=False).status_code == 403
    assert _post(started, path, token=False, htmx=True).status_code == 403


def test_a_plain_post_reviews_and_redirects_back_to_the_list(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")

    response = _post(started, f"/review/{target.id}", {"reviewed": "1", "note_included": "1"})

    assert (response.status_code, response.headers["location"]) == (303, "/review")
    assert [i.description for i in started.review_items()] == [
        "BOLT AND NUT CO",
        "ACME WIDGETS PTY",
    ]
    assert started.review_count() == 2


def test_a_plain_post_keeps_the_page_it_came_from(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")

    response = _post(started, f"/review/{target.id}", {"reviewed": "1", "page": "2"})

    assert response.headers["location"] == "/review?page=2"


def test_an_htmx_post_removes_the_card_and_sends_the_toast_and_the_count(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "ACME WIDGETS PTY")

    response = _post(
        started,
        f"/review/{target.id}",
        {"reviewed": "1", "note_included": "1", "note": "big family shop"},
        htmx=True,
    )

    assert response.status_code == 200
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 2}}
    html = response.text
    assert 'hx-swap-oob="beforeend:#toasts"' in html
    [toast] = elements_with_testid(html, "toast")
    assert toast.text.startswith("Marked reviewed")
    assert toast.child_text("toast-detail") == 'ACME WIDGETS PTY, $45.00, note "big family shop"'
    assert tag_attribute(html, "form", "hx-post") == f"/review/{target.id}/undo"
    assert elements_with_testid(html, "review-card") == []
    assert 'id="review-list"' not in html  # cards remain: the list is left alone


def test_the_last_card_swaps_in_the_empty_state(started: Site, builders: Builders) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()

    response = _post(started, f"/review/{target.id}", {"reviewed": "1"}, htmx=True)

    assert 'id="review-list" hx-swap-oob="true"' in response.text
    assert "All caught up" in visible_text(response.text)
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 0}}


def test_the_last_card_of_a_load_leaves_the_list_alone(started: Site, builders: Builders) -> None:
    builders.import_rows(_fifty_one())
    last = started.client.get("/review?page=2").text
    target_id = elements_with_testid(last, "review-card")[0].attrs["data-id"]

    response = _post(started, f"/review/{target_id}", {"reviewed": "1", "page": "2"}, htmx=True)

    assert 'id="review-list"' not in response.text
    assert "Reload the page" not in response.text
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 50}}


def test_a_note_alone_re_renders_the_card_and_keeps_it_listed(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "ACME WIDGETS PTY")

    response = _post(
        started,
        f"/review/{target.id}",
        {"note_included": "1", "note": "ask about this"},
        htmx=True,
    )

    assert response.status_code == 200
    assert "HX-Trigger" not in response.headers
    [card] = elements_with_testid(response.text, "review-card")
    assert card.attrs["data-id"] == target.id
    assert form_by_action(response.text, f"/review/{target.id}")["note"] == "ask about this"
    assert started.review_count() == 3


def test_a_blank_note_clears_a_saved_one(started: Site, builders: Builders) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()
    _post(started, f"/review/{target.id}", {"note_included": "1", "note": "first"})

    response = _post(started, f"/review/{target.id}", {"note_included": "1", "note": ""}, htmx=True)

    assert form_by_action(response.text, f"/review/{target.id}")["note"] == ""


def test_a_new_category_teaches_the_merchant_and_marks_the_card_reviewed(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")

    response = _post(
        started,
        f"/review/{target.id}",
        {
            "category_id": _category_value(started, "Shopping"),
            "remember_rule": "on",
            "rule_keyword": target.merchant,
        },
        htmx=True,
    )

    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 2}}
    assert [(r.source, r.keyword, r.category) for r in started.rules() if r.source == "Yours"] == [
        ("Yours", "GADGET HUT", "Shopping")  # the card's merchant: the trailing store number goes
    ]
    [row] = [r for r in started.transactions() if r.description == "GADGET HUT 77"]
    assert row.category == "Shopping"


def test_just_this_once_makes_no_rule(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")

    _post(
        started,
        f"/review/{target.id}",
        {"category_id": _category_value(started, "Shopping"), "rule_keyword": target.merchant},
        htmx=True,
    )

    assert [r for r in started.rules() if r.source == "Yours"] == []
    assert started.review_count() == 2


def test_an_unknown_category_re_renders_the_card_with_the_message(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()
    data = {"category_id": "9999", "note_included": "1", "note": "kept", "reviewed": "1"}

    htmx = _post(started, f"/review/{target.id}", data, htmx=True)
    plain = _post(started, f"/review/{target.id}", data)

    for response in (htmx, plain):
        assert response.status_code == 400
        assert "Choose a category" in visible_text(response.text)
        assert form_by_action(response.text, f"/review/{target.id}")["note"] == "kept"
    assert elements_with_testid(htmx.text, "review-card")[0].attrs["data-id"] == target.id
    assert "<html" not in htmx.text
    assert "<html" in plain.text
    assert started.review_count() == 1


def test_a_keyword_that_is_too_long_is_refused_and_changes_nothing(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()

    response = _post(
        started,
        f"/review/{target.id}",
        {
            "category_id": _category_value(started, "Shopping"),
            "remember_rule": "on",
            "rule_keyword": "K" * 300,
            "reviewed": "1",
        },
        htmx=True,
    )

    assert response.status_code == 400
    assert "255 characters" in visible_text(response.text)
    assert started.review_count() == 1
    assert [r for r in started.rules() if r.source == "Yours"] == []


@pytest.mark.parametrize("htmx", [True, False])
def test_an_unknown_or_already_reviewed_card_is_not_found(
    started: Site, builders: Builders, htmx: bool
) -> None:
    builders.import_rows([UNKNOWN[0], CATEGORISED])
    [target] = started.review_items()
    unflagged = next(t for t in started.transactions() if t.description.startswith(GROCER_KEYWORD))
    assert _post(started, f"/review/{target.id}", {"reviewed": "1"}, htmx=htmx).status_code in (
        200,
        303,
    )

    assert _post(started, "/review/9999", {"reviewed": "1"}, htmx=htmx).status_code == 404
    assert _post(started, f"/review/{target.id}", {"reviewed": "1"}, htmx=htmx).status_code == 404
    unflagged_post = _post(started, f"/review/{unflagged.id}", {"reviewed": "1"}, htmx=htmx)
    assert unflagged_post.status_code == 404


def test_undo_brings_the_card_and_the_badge_back(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")
    _post(started, f"/review/{target.id}", {"reviewed": "1"}, htmx=True)
    assert started.review_count() == 2

    response = _post(started, f"/review/{target.id}/undo", htmx=True)

    assert (response.status_code, response.headers["HX-Redirect"]) == (200, "/review")
    assert started.review_count() == 3
    assert "GADGET HUT 77" in [i.description for i in started.review_items()]
    assert set(_badges(started.client.get("/review").text)) == {"3"}


def test_a_plain_undo_redirects_to_the_list(started: Site, builders: Builders) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()
    _post(started, f"/review/{target.id}", {"reviewed": "1"})

    response = _post(started, f"/review/{target.id}/undo")

    assert (response.status_code, response.headers["location"]) == (303, "/review")
    assert started.review_count() == 1


def test_undo_keeps_the_category_and_the_rule(started: Site, builders: Builders) -> None:
    builders.import_rows([UNKNOWN[1]])
    [target] = started.review_items()
    _post(
        started,
        f"/review/{target.id}",
        {
            "category_id": _category_value(started, "Shopping"),
            "remember_rule": "on",
            "rule_keyword": target.merchant,
        },
    )

    response = _post(started, f"/review/{target.id}/undo")

    assert response.status_code == 303
    [row] = started.transactions()
    assert row.category == "Shopping"
    assert [r.keyword for r in started.rules() if r.source == "Yours"] == ["GADGET HUT"]


def test_undo_of_an_unknown_or_unreviewed_card_is_not_found(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()

    assert _post(started, "/review/9999/undo", htmx=True).status_code == 404
    assert _post(started, f"/review/{target.id}/undo", htmx=True).status_code == 404


def test_a_note_saved_here_shows_in_the_transactions_list_and_on_the_dashboard(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([UNKNOWN[0]])
    [target] = started.review_items()

    started.review_update(target, note="big family shop", reviewed=True)

    [row] = started.transactions("2026-11")
    assert row.note == "big family shop"
    assert "big family shop" in visible_text(started.client.get("/dashboard").text)


# Two merchants (so two cards) that one keyword rule, ``ACME``, covers, and an unrelated one.
TWINS = [
    ("2026-11-03", "ACME WIDGETS DEPOT", "45.00"),
    ("2026-11-05", "ACME WIDGETS PTY", "12.50"),
    ("2026-11-09", "BOLT AND NUT CO", "8.20"),
]


def _add_flag(site: Site, transaction_id: str, code: str, params: dict[str, int | str]) -> None:
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        session.add(
            Flag(
                transaction_id=int(transaction_id),
                code=code,
                params=params,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
            )
        )
        session.commit()


def _teach(site: Site, target: TxRow, **extra: str) -> Response:
    data = {
        "category_id": _category_value(site, "Shopping"),
        "remember_rule": "on",
        "rule_keyword": target.merchant,
        **extra,
    }
    return _post(site, f"/review/{target.id}", data, htmx=True)


def test_an_unknown_flag_code_does_not_break_the_page(started: Site, builders: Builders) -> None:
    builders.import_rows(UNKNOWN)
    target = _card(started, "GADGET HUT 77")
    _add_flag(started, target.id, "legacy_code", {})

    response = started.client.get("/review")

    assert response.status_code == 200
    assert "GADGET HUT 77" in visible_text(response.text)
    assert len(elements_with_testid(response.text, "review-card")) == 3


def test_always_categorise_removes_the_twin_card_without_a_reload(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(TWINS)
    saved, twin = [i for i in started.review_items() if i.description.startswith("ACME")]

    response = _teach(started, saved, rule_keyword="ACME")

    assert f'<div id="review-card-{twin.id}" hx-swap-oob="delete"></div>' in response.text
    assert started.review_count() == 1
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 1}}
    assert _post(started, f"/review/{twin.id}", {"reviewed": "1"}, htmx=True).status_code == 404
    assert 'id="review-list"' not in response.text  # BOLT AND NUT CO is still on the page


def test_a_sibling_with_another_flag_is_re_rendered_with_its_new_category(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(TWINS)
    saved, twin = [i for i in started.review_items() if i.description.startswith("ACME")]
    _add_flag(started, twin.id, "new_merchant", {"threshold_minor": 15000})

    response = _teach(started, saved, rule_keyword="ACME")

    assert 'hx-swap-oob="delete"' not in response.text
    [card] = elements_with_testid(response.text, "review-card")
    assert card.attrs["id"] == f"review-card-{twin.id}"
    assert card.attrs["hx-swap-oob"] == "true"
    assert card.child_text("category") == "Shopping"
    assert started.review_count() == 2


def test_the_twin_going_too_empties_the_list(started: Site, builders: Builders) -> None:
    builders.import_rows(TWINS[:2])
    saved, _ = started.review_items()

    response = _teach(started, saved, rule_keyword="ACME")

    assert 'id="review-list" hx-swap-oob="true"' in response.text
    assert "All caught up" in visible_text(response.text)


def _fifty_one() -> list[tuple[str, str, str]]:
    return [
        (f"2026-11-{1 + index % 28:02d}", f"UNKNOWN SHOP {suffix}", "5.00")
        for index, suffix in enumerate(SUFFIXES[:51])
    ]


def test_clearing_every_card_of_a_load_answers_only_with_the_deletes(
    started: Site, builders: Builders
) -> None:
    # Fifty cards one keyword rule covers fill the first load; one older card follows.
    rows = [
        (f"2026-11-{1 + index % 28:02d}", f"ACME WIDGETS {suffix}", "5.00")
        for index, suffix in enumerate(SUFFIXES[:50])
    ]
    builders.import_rows([*rows, ("2026-10-01", "BOLT AND NUT CO", "8.20")])
    first = started.review_items()[0]
    assert first.description.startswith("ACME")

    response = _teach(started, first, page="1", rule_keyword="ACME")

    assert response.text.count('hx-swap-oob="delete"') == 49
    assert 'id="review-list"' not in response.text
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 1}}
    assert started.review_count() == 1


def test_a_normal_get_still_links_onward_and_a_plain_post_still_redirects(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(_fifty_one())

    html = started.client.get("/review").text

    assert len(elements_with_testid(html, "review-more")) == 1
    target = _card(started, f"UNKNOWN SHOP {SUFFIXES[0]}")
    plain = _post(started, f"/review/{target.id}", {"reviewed": "1"})
    assert (plain.status_code, plain.headers["location"]) == (303, "/review")


def test_an_edit_to_a_repayment_takes_the_card_and_the_badge_away(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(UNKNOWN)
    row = next(r for r in started.transactions() if r.description == "GADGET HUT 77")

    started.edit_transaction(row, kind="Repayment")

    assert "GADGET HUT 77" not in [i.description for i in started.review_items()]
    assert started.review_count() == 2


def test_teaching_a_merchant_from_the_edit_drawer_clears_its_cards(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [
            ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
            ("2026-11-09", "EXAMPLE BAKERY HILLTON", "6.20"),
            ("2026-11-16", "ACME WIDGETS PTY", "3.80"),
        ]
    )
    row = next(r for r in started.transactions() if r.description == "EXAMPLE BAKERY HILLTON")

    started.edit_transaction(row, category="Eating Out & Takeaway")

    assert [i.description for i in started.review_items()] == ["ACME WIDGETS PTY"]
    assert started.review_count() == 1
