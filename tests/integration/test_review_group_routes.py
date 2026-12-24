"""The group card's route (ADR-009) and the in-place updates, through the real app."""

import json
import logging
from datetime import date

import pytest
from fastapi import FastAPI
from httpx import Response
from sqlalchemy import event, insert, select

from spend_tracker.db.models import Flag, Transaction
from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    elements_with_testids,
    form_by_action,
    form_value,
    select_options,
    visible_text,
)
from tests.support.rows import insert_rows
from tests.support.site import Site

HTMX = {"HX-Request": "true"}
GROUP = "/review/group"
UNDO = "/review/group/undo"

PAIR: list[Row] = [
    ("2026-11-02", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-03", "ACME WIDGETS PTY", "12.50"),
]
BOLT: Row = ("2026-11-01", "BOLT AND NUT CO", "8.20")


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


def _category(site: Site, name: str) -> str:
    html = site.client.get("/review").text
    return next(value for value, label, _ in select_options(html, "category_id") if label == name)


def test_the_group_card_renders_its_form_and_no_inline_code(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])

    html = started.client.get("/review").text
    fields = form_by_action(html, GROUP)
    [group] = elements_with_testid(html, "review-group")

    assert fields["note_included"] == "1"
    assert fields["rule_keyword"] == "ACME WIDGETS PTY"
    assert fields["category_id"] == _category(started, "Other")
    assert "Keep current categories" not in html
    assert group.child_text("group-total") == "$57.50"
    assert len([e for e in group.nested if e.testid == "review-group-row"]) == 2
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def test_differing_categories_and_notes_start_on_keep_with_an_empty_note(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(PAIR)
    _flag_again(started, "ACME WIDGETS PTY")  # so the hand edit below leaves both listed
    row = started.transactions()[0]
    started.edit_transaction(row, category="Shopping", just_this_once=True, note="one only")

    html = started.client.get("/review").text
    fields = form_by_action(html, GROUP)

    assert (fields["category_id"], fields["note"], fields["note_included"]) == ("", "", "")
    assert ("", "Keep current categories", True) in select_options(html, "category_id")
    assert "Choose a category" not in html
    assert "the chosen category" in visible_text(html)

    # A blank note keeps what each one has; text replaces them all.
    _post(started, GROUP, {**fields, "note": ""})
    assert sorted(r.note for r in started.transactions()) == ["", "one only"]
    _post(started, GROUP, {**fields, "note": "both", "reviewed": "1"})
    assert [r.note for r in started.transactions()] == ["both", "both"]


def test_a_success_over_htmx_removes_the_group_and_sends_the_toast_with_undo(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    saved = _ids(started, "ACME")

    response = _post(
        started,
        GROUP,
        {
            "transaction_ids": saved,
            "note_included": "1",
            "note": "gate hardware",
            "reviewed": "1",
        },
    )

    assert response.status_code == 200
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 1}}
    [toast] = elements_with_testid(response.text, "toast")
    assert toast.child_text("toast-detail") == (
        'ACME WIDGETS PTY, 2 transactions, $57.50, note "gate hardware"'
    )
    assert response.text.count("<form") == 1
    undo = form_by_action(response.text, UNDO)
    assert undo["transaction_ids"] == saved
    assert undo["csrf_token"]
    assert f'hx-post="{UNDO}"' in response.text
    assert elements_with_testids(response.text, "review-card", "review-group") == []
    assert 'id="review-list"' not in response.text


def test_one_transaction_left_in_the_ids_reads_in_the_singular(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(PAIR)
    first = _ids(started).split(".")[0]

    response = _post(started, GROUP, {"transaction_ids": first, "reviewed": "1"})

    [toast] = elements_with_testid(response.text, "toast")
    assert "ACME WIDGETS PTY, 1 transaction, $45.00" in toast.text
    [card] = elements_with_testid(response.text, "review-card")  # the other one takes its place
    assert "hx-swap-oob" not in card.attrs


def test_a_note_only_save_re_renders_the_group(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)

    response = _post(
        started, GROUP, {"transaction_ids": _ids(started), "note_included": "1", "note": "ask"}
    )

    assert response.status_code == 200
    assert "HX-Trigger" not in response.headers
    assert form_by_action(response.text, GROUP)["note"] == "ask"
    assert started.review_count() == 2


@pytest.mark.parametrize(("page", "location"), [("", "/review"), ("2", "/review?page=2")])
def test_a_plain_post_redirects_to_the_page_it_came_from(
    started: Site, builders: Builders, page: str, location: str
) -> None:
    builders.import_rows(PAIR)

    response = _post(
        started,
        GROUP,
        {"transaction_ids": _ids(started), "reviewed": "1", "page": page},
        htmx=False,
    )

    assert (response.status_code, response.headers["location"]) == (303, location)
    assert started.review_count() == 0


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"category_id": "9999"}, "Choose a category"),
        ({"rule_keyword": "K" * 256}, "255 characters"),
    ],
)
def test_a_refused_save_shows_the_group_again_and_changes_nothing(
    started: Site, builders: Builders, extra: dict[str, str], message: str
) -> None:
    builders.import_rows(PAIR)
    data = {
        "transaction_ids": _ids(started),
        "category_id": _category(started, "Shopping"),
        "note_included": "1",
        "note": "typed",
        "remember_rule": "on",
        "reviewed": "1",
        **extra,
    }

    htmx = _post(started, GROUP, data)
    plain = _post(started, GROUP, data, htmx=False)

    for response in (htmx, plain):
        assert response.status_code == 400
        assert message in visible_text(response.text)
        fields = form_by_action(response.text, GROUP)
        assert fields["note"] == "typed"
        assert fields["rule_keyword"] == data.get("rule_keyword", "")
    assert "<html" not in htmx.text
    assert "<html" in plain.text
    assert started.review_count() == 2
    assert [r.note for r in started.transactions()] == ["", ""]
    assert [r for r in started.rules() if r.source == "Yours"] == []


@pytest.mark.parametrize("ids", ["", "abc", "-1", "9999", "1.x.\u00b2", "9" * 40])
def test_ids_with_nothing_open_are_not_found(started: Site, ids: str) -> None:
    response = _post(started, GROUP, {"transaction_ids": ids, "reviewed": "1"})

    assert response.status_code == 404


def test_the_group_route_needs_login(site: Site) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(GROUP, data={"csrf_token": token}, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_group_route_needs_a_csrf_token(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)

    for htmx in (True, False):
        response = _post(started, GROUP, {"reviewed": "1"}, htmx=htmx, token=False)
        assert response.status_code == 403


def test_the_logs_carry_counts_only(
    started: Site, builders: Builders, caplog: pytest.LogCaptureFixture
) -> None:
    builders.import_rows(PAIR)
    ids = _ids(started)
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="spend_tracker"):
        _post(
            started,
            GROUP,
            {"transaction_ids": ids, "note_included": "1", "note": "private", "reviewed": "1"},
        )

    ours = " ".join(
        record.getMessage() for record in caplog.records if record.name.startswith("spend_tracker")
    )
    assert "2 transactions" in ours
    for secret in ("ACME", "45.00", "4500", "private"):
        assert secret not in ours


def test_the_undo_carries_only_the_ids_the_save_acted_on(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)
    first, second = _ids(started).split(".")
    _post(started, f"/review/{first}", {"reviewed": "1"})

    response = _post(started, GROUP, {"transaction_ids": f"{first}.{second}", "reviewed": "1"})

    assert form_by_action(response.text, UNDO)["transaction_ids"] == second


@pytest.mark.parametrize("htmx", [True, False])
def test_undo_puts_the_group_back(started: Site, builders: Builders, htmx: bool) -> None:
    builders.import_rows([*PAIR, BOLT])
    saved = _ids(started, "ACME")
    _post(started, GROUP, {"transaction_ids": saved, "reviewed": "1"})
    assert started.review_count() == 1

    response = _post(started, UNDO, {"transaction_ids": saved}, htmx=htmx)

    if htmx:
        assert (response.status_code, response.headers["HX-Redirect"]) == (200, "/review")
    else:
        assert (response.status_code, response.headers["location"]) == (303, "/review")
    assert started.review_count() == 3
    assert _ids(started, "ACME") == saved
    # A second press finds nothing reviewed.
    assert _post(started, UNDO, {"transaction_ids": saved}, htmx=htmx).status_code == 404


@pytest.mark.parametrize("ids", ["", "abc", "-1", "9999", "unreviewed"])
def test_undo_with_nothing_reviewed_is_not_found(
    started: Site, builders: Builders, ids: str
) -> None:
    builders.import_rows(PAIR)
    if ids == "unreviewed":
        ids = _ids(started)

    assert _post(started, UNDO, {"transaction_ids": ids}).status_code == 404


def test_the_undo_route_needs_login(site: Site) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(UNDO, data={"csrf_token": token}, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_undo_route_needs_a_csrf_token(started: Site) -> None:
    for htmx in (True, False):
        response = _post(started, UNDO, {"transaction_ids": "1"}, htmx=htmx, token=False)
        assert response.status_code == 403


def _seed_flagged(site: Site, merchant: str, count: int) -> str:
    """``count`` identical flagged rows of one merchant; their ids, joined."""
    insert_rows(site, [(date(2026, 11, 2), merchant, 500, "purchase", "Other")] * count)
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        ids = list(session.scalars(select(Transaction.id).where(Transaction.merchant == merchant)))
        session.execute(
            insert(Flag),
            [
                {
                    "transaction_id": id_,
                    "code": "uncategorised",
                    "params": {},
                    "created_at": site.clock.now(),
                }
                for id_ in ids
            ],
        )
        session.commit()
    return ".".join(str(id_) for id_ in ids)


def _statements_for_a_save(site: Site, ids: str, extra: dict[str, str]) -> int:
    app = site.client.app
    assert isinstance(app, FastAPI)
    engine = app.state.session_factory.engine
    token = form_value(site.client.get("/dashboard").text, "csrf_token")
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine, "before_cursor_execute", record)
    response = site.client.post(
        GROUP,
        data={"csrf_token": token, "transaction_ids": ids, "reviewed": "1", **extra},
        headers=HTMX,
    )
    event.remove(engine, "before_cursor_execute", record)
    assert response.status_code == 200
    return len(statements)


@pytest.mark.parametrize("category", ["", "Shopping"])
def test_a_large_group_saves_with_as_many_statements_as_a_small_one(
    started: Site, category: str
) -> None:
    small = _seed_flagged(started, "SMALL CO", 3)
    large = _seed_flagged(started, "LARGE CO", 300)
    extra = {"note_included": "1", "note": "checked"}
    if category:
        extra |= {"category_id": _category(started, category), "remember_rule": "on"}

    few = _statements_for_a_save(started, small, extra)
    many = _statements_for_a_save(started, large, extra)

    assert many == few
    assert started.review_count() == 0


# -- in-place updates ----------------------------------------------------------------------------


def _teach(site: Site, path: str, ids: str) -> Response:
    """Save the card with the keyword rule ``ACME`` -> Shopping."""
    data = {
        "category_id": _category(site, "Shopping"),
        "remember_rule": "on",
        "rule_keyword": "ACME",
        "reviewed": "1",
    }
    if ids:
        data["transaction_ids"] = ids
    return _post(site, path, data)


def _group_ids(site: Site) -> dict[str, str]:
    html = site.client.get("/review").text
    return {
        group.child_text("merchant"): group.attrs["id"]
        for group in elements_with_testid(html, "review-group")
    }


def _flag_again(site: Site, description: str) -> None:
    """A second reason on every transaction with this description, so a sweep leaves it listed."""
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        for id_ in session.scalars(
            select(Transaction.id).where(Transaction.original_description == description)
        ).all():
            session.add(
                Flag(
                    transaction_id=id_,
                    code="new_merchant",
                    params={"threshold_minor": 15000},
                    created_at=site.clock.now(),
                )
            )
        session.commit()


SPREAD: list[Row] = [
    ("2026-11-20", "ACME MAIN", "1.00"),
    ("2026-11-19", "ACME MAIN", "1.00"),
    ("2026-11-18", "ACME GONE", "2.00"),
    ("2026-11-17", "ACME KEPT", "3.00"),
    ("2026-11-16", "ACME PAIR", "4.00"),
    ("2026-11-15", "ACME PAIR", "4.00"),
    ("2026-11-14", "ACME SHRINK EAST", "5.00"),
    ("2026-11-13", "ACME SHRINK EAST", "5.00"),
]


@pytest.mark.parametrize("single", [True, False])
def test_other_cards_are_removed_or_re_rendered_after_a_save(
    started: Site, builders: Builders, single: bool
) -> None:
    saved_rows: list[Row] = [("2026-11-21", "ACME MAIN", "1.00")] if single else SPREAD[:2]
    builders.import_rows([*saved_rows, *SPREAD[2:]])
    _flag_again(started, "ACME KEPT")
    _flag_again(started, "ACME PAIR")
    rows = {row.description: row.id for row in started.review_items()}
    shrink = _group_ids(started)["ACME SHRINK EAST"]
    pair = _group_ids(started)["ACME PAIR"]
    # One of SHRINK EAST's two keeps a second reason.
    app = started.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        session.add(
            Flag(
                transaction_id=int(rows["ACME SHRINK EAST"]),
                code="new_merchant",
                params={"threshold_minor": 15000},
                created_at=started.clock.now(),
            )
        )
        session.commit()

    if single:
        response = _teach(started, f"/review/{rows['ACME MAIN']}", "")
    else:
        response = _teach(started, GROUP, _ids(started, "ACME MAIN"))

    html = response.text
    assert f'<div id="review-card-{rows["ACME GONE"]}" hx-swap-oob="delete"></div>' in html
    cards = {
        card.attrs["id"]: card.attrs["hx-swap-oob"]
        for card in elements_with_testids(html, "review-card", "review-group")
    }
    assert cards == {
        f"review-card-{rows['ACME KEPT']}": "true",
        pair: "true",
        f"review-card-{rows['ACME SHRINK EAST']}": f"outerHTML:#{shrink}",
    }
    assert 'id="review-list"' not in html


def test_what_the_saved_merchant_still_has_open_takes_the_cards_place(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    first = _ids(started, "ACME").split(".")[0]

    response = _post(started, f"/review/{first}", {"reviewed": "1"})

    [card] = elements_with_testid(response.text, "review-card")
    assert card.child_text("description") == "ACME WIDGETS PTY"
    assert "hx-swap-oob" not in card.attrs


def test_the_last_group_swaps_in_the_empty_state(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)

    response = _post(started, GROUP, {"transaction_ids": _ids(started), "reviewed": "1"})

    assert "All caught up" in visible_text(response.text)
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 0}}


def test_the_last_group_of_a_load_leaves_the_list_alone(started: Site, builders: Builders) -> None:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXY"
    newer: list[Row] = [
        ("2026-11-20", f"EXAMPLE SHOP {first}{second}", "9.00")
        for first in "QZ"
        for second in letters
    ]
    builders.import_rows([*newer, *PAIR])
    last = started.client.get("/review?page=2").text
    ids = form_by_action(last, GROUP)["transaction_ids"]

    response = _post(started, GROUP, {"transaction_ids": ids, "reviewed": "1", "page": "2"})

    assert 'id="review-list"' not in response.text
    assert "Reload the page" not in response.text
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 50}}
