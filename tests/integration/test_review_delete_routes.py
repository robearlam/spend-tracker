"""Delete, Delete all and their question on the Review page, through the real app (ADR-012)."""

import json
import logging
import re

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    elements_with_testids,
    form_value,
    forms_by_action,
    link_href,
    visible_text,
)
from tests.support.site import Site

HTMX = {"HX-Request": "true"}
ASK = "/review/delete/ask"
DELETE = "/review/delete"
CANT_UNDO = "This can't be undone. Importing the statement again brings it back."
CANT_UNDO_MANY = "This can't be undone. Importing their statements again brings them back."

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
    return ".".join(row.id for row in site.review_items() if text in row.description)


def _toast(response: Response) -> str:
    [toast] = elements_with_testid(response.text, "toast")
    return toast.child_text("toast-detail")


def _many() -> list[Row]:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXY"
    return [
        ("2026-11-20", f"EXAMPLE SHOP {first}{second}", "9.00")
        for first in "QZ"
        for second in letters
    ]


def test_each_card_has_its_delete_forms(started: Site, builders: Builders) -> None:
    builders.import_rows([*PAIR, BOLT])
    first, second = _ids(started, "ACME").split(".")
    bolt = _ids(started, "BOLT")

    html = started.client.get("/review").text
    forms = forms_by_action(html, ASK)

    assert [fields["transaction_ids"] for fields in forms] == [
        first,
        second,
        f"{first}.{second}",
        bolt,
    ]
    assert all(set(fields) == {"csrf_token", "transaction_ids", "page"} for fields in forms)
    assert all(fields["csrf_token"] and fields["page"] == "1" for fields in forms)
    assert len(elements_with_testid(html, "review-delete")) == 3
    assert len(elements_with_testid(html, "review-delete-all")) == 1
    assert 'id="dialog"' in html
    for article in re.findall(r"<article.*?</article>", html, re.DOTALL):
        tags = re.findall(r"<form|</form>", article)
        assert tags == ["<form", "</form>"] * (len(tags) // 2)
        actions = re.findall(r'<form method="post" action="([^"]*)"', article)
        assert actions[-2:] == [ASK, "/review/hide"]
    assert "style=" not in html


@pytest.mark.parametrize("htmx", [True, False])
def test_the_question_about_one_transaction(started: Site, builders: Builders, htmx: bool) -> None:
    builders.import_rows([*PAIR, REFUND])
    refund = _ids(started).split(".")[-1]
    before = _ids(started)

    response = _post(started, ASK, {"transaction_ids": refund}, htmx=htmx)

    assert response.status_code == 200
    text = visible_text(response.text)
    assert "Delete this transaction?" in text
    assert "ACME WIDGETS PTY" in text
    assert "\u2212$15.00" in text
    assert CANT_UNDO in text
    assert link_href(response.text, "Cancel") == "/review"
    [fields] = forms_by_action(response.text, DELETE)
    assert (fields["transaction_ids"], fields["page"]) == (refund, "1")
    assert ("<html" in response.text) is not htmx
    assert (f'hx-post="{DELETE}"' in response.text) is htmx
    assert ('hx-target="#review-group-' in response.text) is htmx
    assert _ids(started) == before


def test_the_question_about_several_names_those_still_open(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(PAIR)

    response = _post(started, ASK, {"transaction_ids": f"{_ids(started)}.9999", "page": "2"})

    text = visible_text(response.text)
    assert "Delete all 2 transactions from ACME WIDGETS PTY?" in text
    assert CANT_UNDO_MANY in text
    assert link_href(response.text, "Cancel") == "/review?page=2"
    [fields] = forms_by_action(response.text, DELETE)
    assert fields["transaction_ids"] == _ids(started)


def test_deleting_a_single_card_removes_it_and_sends_the_toast(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])

    response = _post(started, DELETE, {"transaction_ids": _ids(started, "BOLT")})

    assert response.status_code == 200
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 2}}
    assert _toast(response) == "BOLT AND NUT CO, $8.20"
    assert "Deleted · BOLT AND NUT CO, $8.20" in visible_text(response.text)
    assert "Undo" not in response.text
    assert elements_with_testids(response.text, "review-card", "review-group") == []
    assert started.review_count() == 2


def test_deleting_one_row_of_a_group_answers_with_the_single_card(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, BOLT])
    first = _ids(started, "ACME").split(".")[0]

    response = _post(started, DELETE, {"transaction_ids": first})

    [card] = elements_with_testids(response.text, "review-card", "review-group")
    assert card.testid == "review-card"
    assert card.child_text("amount") == "$12.50"
    assert "BOLT" not in response.text


def test_delete_all_names_the_merchant_the_count_and_the_total_less_refunds(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([*PAIR, REFUND, BOLT])

    response = _post(started, DELETE, {"transaction_ids": _ids(started, "ACME")})

    assert _toast(response) == "ACME WIDGETS PTY, 3 transactions, $42.50"
    assert elements_with_testids(response.text, "review-card", "review-group") == []
    assert [row.description for row in started.transactions()] == ["BOLT AND NUT CO"]


def test_deleting_the_last_card_shows_the_empty_state(started: Site, builders: Builders) -> None:
    builders.import_rows(PAIR)

    response = _post(started, DELETE, {"transaction_ids": _ids(started)})

    assert "All caught up" in visible_text(response.text)
    assert json.loads(response.headers["HX-Trigger"]) == {"review-changed": {"count": 0}}


@pytest.mark.parametrize(("page", "location"), [("", "/review"), ("2", "/review?page=2")])
def test_a_plain_delete_redirects_to_the_page_it_came_from(
    started: Site, builders: Builders, page: str, location: str
) -> None:
    builders.import_rows(PAIR)

    response = _post(started, DELETE, {"transaction_ids": _ids(started), "page": page}, htmx=False)

    assert (response.status_code, response.headers["location"]) == (303, location)
    assert started.review_count() == 0


def test_the_delete_forms_of_page_two_say_so(started: Site, builders: Builders) -> None:
    builders.import_rows([*_many(), *PAIR])

    forms = forms_by_action(started.client.get("/review?page=2").text, ASK)

    assert [fields["page"] for fields in forms] == ["2"] * 3


@pytest.mark.parametrize("path", [ASK, DELETE])
@pytest.mark.parametrize("ids", ["", "abc", "9999", "hidden"])
def test_nothing_open_is_not_found(started: Site, builders: Builders, path: str, ids: str) -> None:
    builders.import_rows(PAIR)
    if ids == "hidden":
        ids = _ids(started).split(".")[0]
        _post(started, "/review/hide", {"transaction_ids": ids})

    for htmx in (True, False):
        assert _post(started, path, {"transaction_ids": ids}, htmx=htmx).status_code == 404


@pytest.mark.parametrize("path", [ASK, DELETE])
def test_the_delete_routes_need_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(
        path, data={"csrf_token": token, "transaction_ids": "1"}, follow_redirects=False
    )

    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", [ASK, DELETE])
def test_the_delete_routes_need_a_csrf_token(started: Site, path: str) -> None:
    for htmx in (True, False):
        response = _post(started, path, {"transaction_ids": "1"}, htmx=htmx, token=False)
        assert response.status_code == 403


def test_the_delete_logs_carry_counts_only(
    started: Site, builders: Builders, caplog: pytest.LogCaptureFixture
) -> None:
    builders.import_rows(PAIR)
    ids = _ids(started)
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="spend_tracker"):
        _post(started, ASK, {"transaction_ids": ids})
        _post(started, DELETE, {"transaction_ids": ids})

    ours = " ".join(
        record.getMessage() for record in caplog.records if record.name.startswith("spend_tracker")
    )
    assert "Transactions deleted: 2" in ours
    for secret in ("ACME", "45.00", "4500"):
        assert secret not in ours
