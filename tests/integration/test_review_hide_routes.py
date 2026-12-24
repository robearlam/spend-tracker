"""Hide, Hide all and Undo on the Review page, through the real app (ADR-011)."""

import json
import logging
import re

import pytest
from fastapi import FastAPI
from httpx import Response
from sqlalchemy import select

from spend_tracker.db.models import Flag, LearnedRule, Transaction
from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    elements_with_testids,
    form_by_action,
    form_value,
    forms_by_action,
    visible_text,
)
from tests.support.site import Site

HTMX = {"HX-Request": "true"}
HIDE = "/review/hide"
UNDO = "/review/hide/undo"

PAIR: list[Row] = [
    ("2026-11-02", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-03", "ACME WIDGETS PTY", "12.50"),
]
BOLT: Row = ("2026-11-01", "BOLT AND NUT CO", "8.20")
REFUND: Row = ("2026-11-04", "ACME WIDGETS PTY", "-15.00")


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


def _post(
    site: Site, path: str, data: dict[str, str], *, htmx: bool = True, token: bool = True
) -> Response:
    fields = dict(data)
    if token:
        fields["csrf_token"] = form_value(site.client.get("/dashboard").text, "csrf_token")
    response: Response = site.client.post(
        path, data=fields, headers=HTMX if htmx else None, follow_redirects=False
    )
    return response


def _ids(site: Site, text: str = "") -> str:
    """The ids of the open transactions whose description contains ``text``, joined as the form
    sends them."""
    return ".".join(row.id for row in site.review_items() if text in row.description)


def _toast(response: Response) -> str:
    [toast] = elements_with_testid(response.text, "toast")
    return toast.child_text("toast-detail")


def _stored(site: Site) -> list[tuple[object, ...]]:
    """Everything a hide must leave alone."""
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        rows = session.execute(
            select(
                Transaction.id,
                Transaction.category_id,
                Transaction.categorised_by,
                Transaction.note,
                Transaction.reviewed,
            ).order_by(Transaction.id)
        )
        flags = session.execute(select(Flag.transaction_id, Flag.code).order_by(Flag.id))
        rules = session.execute(select(LearnedRule.id).order_by(LearnedRule.id))
        return [tuple(row) for result in (rows, flags, rules) for row in result]


def test_each_card_has_its_hide_forms_beside_its_save_form(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    first, second = _ids(started, "ACME").split(".")
    bolt = _ids(started, "BOLT")

    html = started.client.get("/review").text
    forms = forms_by_action(html, HIDE)

    assert [fields["transaction_ids"] for fields in forms] == [
        first,
        second,
        f"{first}.{second}",
        bolt,
    ]
    assert all(fields["csrf_token"] and fields["page"] == "1" for fields in forms)
    assert set(forms[0]) == {"csrf_token", "transaction_ids", "page"}
    assert len(elements_with_testid(html, "review-hide")) == 3
    assert len(elements_with_testid(html, "review-hide-all")) == 1
    # No form is inside another. The save form comes before the card's own Hide or Hide all;
    # a group's row forms sit in the row list, above it.
    for article in re.findall(r"<article.*?</article>", html, re.DOTALL):
        tags = re.findall(r"<form|</form>", article)
        assert tags == ["<form", "</form>"] * (len(tags) // 2)
        actions = re.findall(r'<form method="post" action="([^"]*)"', article)
        assert actions[-1] == HIDE
        assert actions[-2] != HIDE
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def _many() -> list[Row]:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXY"
    return [
        ("2026-11-20", f"EXAMPLE SHOP {first}{second}", "9.00")
        for first in "QZ"
        for second in letters
    ]


def test_the_hide_forms_of_page_two_say_so(started: Site, builders: Builders) -> None:
    builders.import_rows([*_many(), *PAIR])

    forms = forms_by_action(started.client.get("/review?page=2").text, HIDE)

    assert [fields["page"] for fields in forms] == ["2"] * 3


def test_hiding_a_single_card_removes_it_and_sends_the_toast(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    bolt = _ids(started, "BOLT")

    response = _post(started, HIDE, {"transaction_ids": bolt})

    assert response.status_code == 200
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 2}}
    assert _toast(response) == "BOLT AND NUT CO, $8.20"
    assert "Hidden · BOLT AND NUT CO, $8.20" in visible_text(response.text)
    undo = form_by_action(response.text, UNDO)
    assert undo["transaction_ids"] == bolt
    assert undo["csrf_token"]
    assert f'hx-post="{UNDO}"' in response.text
    assert elements_with_testids(response.text, "review-card", "review-group") == []
    assert 'id="review-list"' not in response.text
    assert started.review_count() == 2


def test_hiding_one_row_of_a_group_answers_with_the_single_card(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    first = _ids(started, "ACME").split(".")[0]

    response = _post(started, HIDE, {"transaction_ids": first})

    assert _toast(response) == "ACME WIDGETS PTY, $45.00"
    [card] = elements_with_testids(response.text, "review-card", "review-group")
    assert card.testid == "review-card"
    assert card.child_text("amount") == "$12.50"
    assert "hx-swap-oob" not in card.attrs
    assert "BOLT" not in response.text


def test_hide_all_names_the_merchant_the_count_and_the_total_less_refunds(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, REFUND, BOLT])
    ids = _ids(started, "ACME")

    response = _post(started, HIDE, {"transaction_ids": ids})

    assert _toast(response) == "ACME WIDGETS PTY, 3 transactions, $42.50"
    assert form_by_action(response.text, UNDO)["transaction_ids"] == ids
    assert elements_with_testids(response.text, "review-card", "review-group") == []


def test_a_hidden_refund_reads_as_negative(started: Site, builders: Builders) -> None:
    builders.import_rows([*PAIR, REFUND])
    refund = _ids(started).split(".")[-1]

    response = _post(started, HIDE, {"transaction_ids": refund})

    assert _toast(response) == "ACME WIDGETS PTY, \u2212$15.00"


def test_hiding_the_last_card_shows_the_empty_state(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)

    response = _post(started, HIDE, {"transaction_ids": _ids(started)})

    assert "All caught up" in visible_text(response.text)
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 0}}


def test_hiding_the_last_card_of_a_load_leaves_the_list_alone(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*_many(), *PAIR])
    last = started.client.get("/review?page=2").text
    ids = forms_by_action(last, HIDE)[-1]["transaction_ids"]

    response = _post(started, HIDE, {"transaction_ids": ids, "page": "2"})

    assert 'id="review-list"' not in response.text
    assert "Reload the page" not in response.text


@pytest.mark.parametrize(("page", "location"), [("", "/review"), ("2", "/review?page=2")])
def test_a_plain_hide_redirects_to_the_page_it_came_from(
    started: Site, builders: Builders, page: str, location: str
) -> None:
    builders.import_rows(PAIR)

    response = _post(started, HIDE, {"transaction_ids": _ids(started), "page": page}, htmx=False)

    assert (response.status_code, response.headers["location"]) == (303, location)
    assert started.review_count() == 0


@pytest.mark.parametrize("ids", ["", "abc", "9999", "hidden"])
def test_hiding_nothing_visible_is_not_found(started: Site, builders: Builders, ids: str) -> None:
    builders.import_rows(PAIR)
    if ids == "hidden":
        ids = _ids(started).split(".")[0]
        _post(started, HIDE, {"transaction_ids": ids})

    for htmx in (True, False):
        assert _post(started, HIDE, {"transaction_ids": ids}, htmx=htmx).status_code == 404


def test_a_partly_stale_hide_all_reports_only_what_it_hid(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(PAIR)
    first, second = _ids(started).split(".")
    _post(started, HIDE, {"transaction_ids": first})

    response = _post(started, HIDE, {"transaction_ids": f"{first}.{second}.9999"})

    assert _toast(response) == "ACME WIDGETS PTY, $12.50"
    assert form_by_action(response.text, UNDO)["transaction_ids"] == second


@pytest.mark.parametrize("htmx", [True, False])
def test_undo_unhides_those_ids_only(started: Site, builders: Builders, htmx: bool) -> None:
    builders.import_rows([*PAIR, BOLT])
    acme = _ids(started, "ACME")
    _post(started, HIDE, {"transaction_ids": _ids(started, "BOLT")})
    _post(started, HIDE, {"transaction_ids": acme})

    response = _post(started, UNDO, {"transaction_ids": acme}, htmx=htmx)

    if htmx:
        assert (response.status_code, response.headers["HX-Redirect"]) == (200, "/review")
    else:
        assert (response.status_code, response.headers["location"]) == (303, "/review")
    assert _ids(started) == acme
    # A second press finds nothing hidden.
    assert _post(started, UNDO, {"transaction_ids": acme}, htmx=htmx).status_code == 404


@pytest.mark.parametrize("ids", ["", "abc", "9999", "visible"])
def test_undo_with_nothing_hidden_is_not_found(started: Site, builders: Builders, ids: str) -> None:
    builders.import_rows(PAIR)
    if ids == "visible":
        ids = _ids(started)

    assert _post(started, UNDO, {"transaction_ids": ids}).status_code == 404


def test_a_group_save_after_a_row_was_hidden_acts_on_the_rest(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    saved = _ids(started, "ACME")
    hidden_id = saved.split(".")[0]
    _post(started, HIDE, {"transaction_ids": hidden_id})

    response = _post(
        started,
        "/review/group",
        {"transaction_ids": saved, "note_included": "1", "note": "gate", "reviewed": "1"},
    )

    assert response.status_code == 200
    app = started.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        gone = session.get(Transaction, int(hidden_id))
        assert gone is not None
        assert (gone.hidden, gone.note, gone.reviewed) == (True, None, False)


def test_hide_then_undo_changes_nothing_else(started: Site, builders: Builders) -> None:
    builders.import_rows([*PAIR, BOLT])
    ids = _ids(started, "ACME")
    _post(started, "/review/group", {"transaction_ids": ids, "note_included": "1", "note": "ask"})
    before = _stored(started)

    _post(started, HIDE, {"transaction_ids": ids})
    assert _stored(started) == before
    _post(started, UNDO, {"transaction_ids": ids})

    assert _stored(started) == before


@pytest.mark.parametrize("path", [HIDE, UNDO])
def test_the_hide_routes_need_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(
        path, data={"csrf_token": token, "transaction_ids": "1"}, follow_redirects=False
    )

    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", [HIDE, UNDO])
def test_the_hide_routes_need_a_csrf_token(started: Site, path: str) -> None:
    for htmx in (True, False):
        response = _post(started, path, {"transaction_ids": "1"}, htmx=htmx, token=False)
        assert response.status_code == 403


def test_the_logs_carry_counts_only(
    started: Site, builders: Builders, caplog: pytest.LogCaptureFixture
) -> None:
    builders.import_rows(PAIR)
    ids = _ids(started)
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="spend_tracker"):
        _post(started, HIDE, {"transaction_ids": ids})
        _post(started, UNDO, {"transaction_ids": ids})

    ours = " ".join(
        record.getMessage() for record in caplog.records if record.name.startswith("spend_tracker")
    )
    assert "Transactions hidden: 2" in ours
    assert "Transactions unhidden: 2" in ours
    for secret in ("ACME", "45.00", "4500"):
        assert secret not in ours
