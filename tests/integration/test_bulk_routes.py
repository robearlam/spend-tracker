"""The Transactions list's bulk form, ``POST /transactions/bulk-category`` and the two bulk delete
routes (ADR-013)."""

import logging
import time
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    form_value,
    hidden_fields,
    link_href,
    select_options,
    visible_text,
)
from tests.support.rows import insert_rows
from tests.support.site import Site

MESSAGE_PARAMETERS = {"bulk", "n", "skipped"}
STALE = (
    "Nothing was changed. The list may have changed since you selected those rows. "
    "Select them again."
)
ROWS: list[Row] = [
    ("2026-11-03", "EXAMPLE CAFE", "5.50"),
    ("2026-11-04", "EXAMPLE PROVIDORE", "38.00"),
    ("2026-11-05", "PAYMENT - THANK YOU", "-500.00"),
    ("2026-11-06", "PAYMENT - THANK YOU", "-300.00"),
]
BUDGET_SECONDS = 2.0


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(ROWS)
    return site


def _page(site: Site, path: str) -> str:
    response = site.client.get(path, follow_redirects=False)
    assert response.status_code == 200
    return str(response.text)


def _ids(html: str) -> list[str]:
    return [row.attrs["data-id"] for row in elements_with_testid(html, "tx-row")]


def _shopping(html: str) -> str:
    return {label: value for value, label, _ in select_options(html, "bulk_category")}["Shopping"]


def _apply(site: Site, path: str, ids: list[str] | None = None, **fields: str) -> Response:
    html = _page(site, path)
    data: dict[str, object] = {
        **hidden_fields(html, form_id="bulk-form"),
        "ids": _ids(html) if ids is None else ids,
        "bulk_category": _shopping(html),
        **fields,
    }
    response: Response = site.client.post(
        "/transactions/bulk-category", data=data, follow_redirects=False
    )
    return response


@pytest.mark.parametrize(
    ("path", "first", "last", "search", "kind", "next_url"),
    [
        (
            "/transactions?month=2026-11",
            "2026-11-01",
            "2026-11-30",
            "",
            "",
            "/transactions?month=2026-11",
        ),
        ("/transactions?month=all", "", "", "", "", "/transactions?month=all"),
        (
            "/transactions?from=2026-11-02&to=2026-11-04&q=example&type=purchase",
            "2026-11-02",
            "2026-11-04",
            "example",
            "purchase",
            "/transactions?from=2026-11-02&to=2026-11-04&q=example&type=purchase",
        ),
    ],
)
def test_the_form_says_what_is_listed(
    seeded: Site, path: str, first: str, last: str, search: str, kind: str, next_url: str
) -> None:
    html = _page(seeded, path)

    fields = hidden_fields(html, form_id="bulk-form")

    assert fields.pop("csrf_token") != [""]
    assert fields == {
        "date_from": [first],
        "date_to": [last],
        "q": [search],
        "category": [""],
        "type": [kind],
        "total": [str(len(_ids(html)))],
        "next": [next_url],
    }
    # The test id parser skips void elements, so the checkboxes are read from the markup.
    for transaction_id in _ids(html):
        assert html.count(f'name="ids" value="{transaction_id}"') == 1
    assert html.count('data-testid="row-select"') == len(_ids(html))
    assert html.count('data-testid="select-all"') == 1
    assert elements_with_testid(html, "bulk-select-matching") == []


def test_a_second_page_posts_the_total_and_offers_all_matching(site: Site) -> None:
    site.start()
    insert_rows(site, [(date(2026, 11, 2), "EXAMPLE CAFE", 550, "purchase", "Other")] * 60)

    html = _page(site, "/transactions?month=2026-11&page=2")

    fields = hidden_fields(html, form_id="bulk-form")
    assert (fields["total"], fields["next"]) == (["60"], ["/transactions?month=2026-11&page=2"])
    [offer] = elements_with_testid(html, "bulk-select-matching")
    assert offer.text == "Select all 60 matching transactions"


@pytest.mark.parametrize(
    "path",
    [
        "/transactions?month=2026-11",
        "/transactions?from=2026-11-01&to=2026-11-04&q=example",
        "/transactions?year=2026&type=purchase",
    ],
)
def test_the_answer_returns_to_the_same_list_and_leaves_the_message_out_of_links(
    seeded: Site, path: str
) -> None:
    before = _ids(_page(seeded, path))

    response = _apply(seeded, path, before)

    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith(f"{path}&bulk=moved&n=")
    landing = _page(seeded, location)
    assert _ids(landing) == before
    [toast] = elements_with_testid(landing, "toast")
    assert " moved to Shopping." in toast.text
    fields = hidden_fields(landing, form_id="bulk-form")
    assert fields["next"] == [path]
    assert (
        fields["date_from"] == hidden_fields(_page(seeded, path), form_id="bulk-form")["date_from"]
    )
    for address in [*_addresses(landing), fields["next"][0]]:
        query = parse_qs(urlsplit(address).query)
        assert not MESSAGE_PARAMETERS & query.keys(), address
        assert all(len(end) == 10 for end in query.get("to", [])), address


def _addresses(html: str) -> list[str]:
    """Every ``href`` and ``action`` on a page."""
    pieces = [part for attribute in ('href="', 'action="') for part in html.split(attribute)[1:]]
    return [piece.split('"', 1)[0].replace("&amp;", "&") for piece in pieces]


@pytest.mark.parametrize(
    ("wanted", "message"),
    [
        (
            ["EXAMPLE CAFE", "PAYMENT - THANK YOU"],
            "1 transaction moved to Shopping. 2 repayments skipped.",
        ),
        (["EXAMPLE CAFE", "EXAMPLE PROVIDORE"], "2 transactions moved to Shopping."),
        (["PAYMENT - THANK YOU"], "0 transactions moved to Shopping. 2 repayments skipped."),
    ],
)
def test_the_message_counts_what_moved_and_what_was_skipped(
    seeded: Site, wanted: list[str], message: str
) -> None:
    path = "/transactions?month=2026-11"
    ids = [row.id for row in seeded.transactions() if row.description in wanted]

    landing = _page(seeded, _apply(seeded, path, ids).headers["location"])

    [toast] = elements_with_testid(landing, "toast")
    assert toast.text == message


def test_one_repayment_is_worded_in_the_singular(seeded: Site) -> None:
    by_description = {row.description: row.id for row in seeded.transactions()}
    ids = [by_description["EXAMPLE CAFE"], by_description["PAYMENT - THANK YOU"]]

    location = _apply(seeded, "/transactions?month=2026-11", ids).headers["location"]

    assert "1 repayment skipped." in visible_text(_page(seeded, location))


@pytest.mark.parametrize(
    "path",
    ["/transactions?month=2026-11", "/transactions?from=2026-11-01&to=2026-11-04"],
)
def test_a_refused_change_says_nothing_was_changed(seeded: Site, path: str) -> None:
    response = _apply(seeded, path, ["999999"])

    assert response.headers["location"] == f"{path}&bulk=stale"
    [toast] = elements_with_testid(_page(seeded, response.headers["location"]), "toast")
    assert toast.text == STALE


@pytest.mark.parametrize(
    "query",
    [
        "bulk=deleted",
        "bulk=deleted&n=x",
        "bulk=deleted&n=-1",
        "bulk=moved",
        "bulk=moved&n=1&skipped=0",
        "bulk=moved&n=-1&skipped=0&to=1",
        "bulk=moved&n=1&skipped=x&to=1",
        "bulk=moved&n=1234567890&skipped=0&to=1",
        "bulk=moved&n=1&skipped=0&to=999999",
        "bulk=moved&n=1&skipped=0&to=%3Cb%3E",
        "n=1&skipped=0",
    ],
)
def test_unusable_message_parameters_are_ignored(seeded: Site, query: str) -> None:
    html = _page(seeded, f"/transactions?month=2026-11&{query}")

    assert elements_with_testid(html, "toast") == []
    assert len(_ids(html)) == len(ROWS)


@pytest.mark.parametrize(
    "fields",
    [{"bulk_category": ""}, {"ids": ""}],
    ids=["no category", "no rows"],
)
def test_nothing_selected_or_chosen_goes_back_without_a_message(
    seeded: Site, fields: dict[str, str]
) -> None:
    path = "/transactions?month=2026-11"
    html = _page(seeded, path)
    data: dict[str, object] = {
        **hidden_fields(html, form_id="bulk-form"),
        "bulk_category": _shopping(html),
    }
    if "bulk_category" in fields:
        data.update(ids=_ids(html), bulk_category="")

    response = seeded.client.post("/transactions/bulk-category", data=data, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, path)
    assert "Shopping" not in {row.category for row in seeded.transactions()}


@pytest.mark.parametrize("asked", ["https://example.com/", "//example.com/", "/dashboard", ""])
def test_an_unsafe_next_goes_to_the_list(seeded: Site, asked: str) -> None:
    response = _apply(seeded, "/transactions?month=2026-11", next=asked)

    assert response.headers["location"].startswith("/transactions?bulk=moved&")


def test_apply_without_a_token_is_forbidden(seeded: Site) -> None:
    response = _apply(seeded, "/transactions?month=2026-11", csrf_token="")

    assert response.status_code == 403
    assert "Shopping" not in {row.category for row in seeded.transactions()}


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(
        "/transactions/bulk-category",
        data={"csrf_token": token, "ids": "1", "bulk_category": "1"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")


ASK = "/transactions/bulk-delete/ask"
DELETE = "/transactions/bulk-delete"
MONTH = "/transactions?month=2026-11"
CANT_UNDO = "This can't be undone. Importing their statements again brings them back."
HTMX = {"HX-Request": "true"}


def _selection(site: Site, path: str, ids: list[str] | None = None) -> dict[str, object]:
    """What the list's form posts with these rows (all of the page's by default) ticked."""
    html = _page(site, path)
    return {**hidden_fields(html, form_id="bulk-form"), "ids": _ids(html) if ids is None else ids}


def _post(site: Site, action: str, data: dict[str, object], *, htmx: bool = False) -> Response:
    response: Response = site.client.post(
        action, data=data, headers=HTMX if htmx else {}, follow_redirects=False
    )
    return response


def _destination(response: Response, *, htmx: bool) -> str:
    assert response.status_code == (200 if htmx else 303)
    return str(response.headers["hx-redirect" if htmx else "location"])


@pytest.mark.parametrize("htmx", [True, False], ids=["dialog", "page"])
def test_asking_shows_the_question_and_deletes_nothing(seeded: Site, htmx: bool) -> None:
    selection = _selection(seeded, MONTH)

    response = _post(seeded, ASK, selection, htmx=htmx)

    assert response.status_code == 200
    html = response.text
    assert ("<dialog data-modal" in html) is htmx
    assert ("<html" in html) is not htmx
    text = visible_text(html)
    assert "Delete 4 transactions?" in text
    assert CANT_UNDO in text
    assert link_href(html, "Cancel") == MONTH
    assert ('hx-post="/transactions/bulk-delete"' in html) is htmx
    fields = hidden_fields(html, action=DELETE)
    assert fields.pop("csrf_token") != [""]
    assert fields == {
        "next": [MONTH],
        "ids": selection["ids"],
        "date_from": ["2026-11-01"],
        "date_to": ["2026-11-30"],
        "q": [""],
        "category": [""],
        "type": [""],
        "total": ["4"],
    }
    assert len(seeded.transactions()) == len(ROWS)


def test_asking_about_all_matching_passes_no_ids(seeded: Site) -> None:
    data = {**_selection(seeded, f"{MONTH}&q=example&type=purchase"), "all_matching": "1"}

    html = _post(seeded, ASK, data).text

    fields = hidden_fields(html, action=DELETE)
    assert "ids" not in fields
    assert (fields["all_matching"], fields["total"]) == (["1"], ["2"])
    assert (fields["q"], fields["type"]) == (["example"], ["purchase"])


def test_one_transaction_is_asked_about_and_reported_in_the_singular(seeded: Site) -> None:
    ids = _ids(_page(seeded, MONTH))[:1]
    selection = _selection(seeded, MONTH, ids)

    question = _post(seeded, ASK, selection)
    deleted = _post(seeded, DELETE, selection)

    assert "Delete 1 transaction?" in visible_text(question.text)
    location = _destination(deleted, htmx=False)
    assert location == f"{MONTH}&bulk=deleted&n=1"
    [toast] = elements_with_testid(_page(seeded, location), "toast")
    assert toast.text == "1 transaction deleted."


@pytest.mark.parametrize(
    "path",
    [MONTH, "/transactions?from=2026-11-01&to=2026-11-04&q=example"],
)
@pytest.mark.parametrize("htmx", [True, False], ids=["htmx", "plain"])
def test_deleting_keeps_the_timeframe_and_leaves_the_message_out_of_links(
    seeded: Site, path: str, htmx: bool
) -> None:
    ids = _ids(_page(seeded, path))[:2]

    response = _post(seeded, DELETE, _selection(seeded, path, ids), htmx=htmx)

    location = _destination(response, htmx=htmx)
    assert location == f"{path}&bulk=deleted&n=2"
    landing = _page(seeded, location)
    [toast] = elements_with_testid(landing, "toast")
    assert toast.text == "2 transactions deleted."
    assert not set(ids) & set(_ids(landing))
    assert len(seeded.transactions()) == len(ROWS) - 2
    fields = hidden_fields(landing, form_id="bulk-form")
    assert fields["next"] == [path]
    for address in [*_addresses(landing), fields["next"][0]]:
        query = parse_qs(urlsplit(address).query)
        assert not MESSAGE_PARAMETERS & query.keys(), address


def test_deleting_all_of_the_last_page_shows_the_new_last_page(site: Site) -> None:
    site.start()
    insert_rows(site, [(date(2026, 11, 2), "EXAMPLE CAFE", 550, "purchase", "Other")] * 60)

    location = _destination(_post(site, DELETE, _selection(site, f"{MONTH}&page=2")), htmx=False)

    assert location == f"{MONTH}&page=2&bulk=deleted&n=10"
    landing = _page(site, location)
    assert len(_ids(landing)) == 50
    assert hidden_fields(landing, form_id="bulk-form")["next"] == [MONTH]


@pytest.mark.parametrize("htmx", [True, False], ids=["htmx", "plain"])
@pytest.mark.parametrize("action", [ASK, DELETE])
def test_a_row_added_since_the_list_was_shown_refuses_all_matching(
    seeded: Site, builders: Builders, action: str, htmx: bool
) -> None:
    data = {**_selection(seeded, MONTH), "all_matching": "1"}
    builders.import_rows([("2026-11-07", "EXAMPLE BOOKS", "12.00")])

    location = _destination(_post(seeded, action, data, htmx=htmx), htmx=htmx)

    assert location == f"{MONTH}&bulk=stale"
    [toast] = elements_with_testid(_page(seeded, location), "toast")
    assert toast.text == STALE
    assert len(seeded.transactions()) == len(ROWS) + 1


@pytest.mark.parametrize("htmx", [True, False], ids=["htmx", "plain"])
@pytest.mark.parametrize("action", [ASK, DELETE])
def test_a_ticked_row_deleted_meanwhile_refuses_the_selection(
    seeded: Site, action: str, htmx: bool
) -> None:
    data = _selection(seeded, MONTH)
    ids = _ids(_page(seeded, MONTH))
    assert _post(seeded, DELETE, {**data, "ids": ids[:1]}).status_code == 303

    location = _destination(_post(seeded, action, data, htmx=htmx), htmx=htmx)

    assert location == f"{MONTH}&bulk=stale"
    assert len(seeded.transactions()) == len(ROWS) - 1


@pytest.mark.parametrize("action", [ASK, DELETE])
def test_nothing_ticked_goes_back_without_a_message(seeded: Site, action: str) -> None:
    response = _post(seeded, action, _selection(seeded, MONTH, []))

    assert _destination(response, htmx=False) == MONTH
    assert len(seeded.transactions()) == len(ROWS)


@pytest.mark.parametrize("asked", ["https://example.com/", "//example.com/", "/dashboard", ""])
def test_an_unsafe_next_from_a_bulk_delete_goes_to_the_list(seeded: Site, asked: str) -> None:
    data = {**_selection(seeded, MONTH), "next": asked}

    assert link_href(_post(seeded, ASK, data).text, "Cancel") == "/transactions"
    location = _destination(_post(seeded, DELETE, data), htmx=False)

    assert location == "/transactions?bulk=deleted&n=4"


@pytest.mark.parametrize("action", [ASK, DELETE])
def test_a_bulk_delete_without_a_token_is_forbidden(seeded: Site, action: str) -> None:
    data = {**_selection(seeded, MONTH), "csrf_token": ""}

    response = _post(seeded, action, data)

    assert response.status_code == 403
    assert len(seeded.transactions()) == len(ROWS)


@pytest.mark.parametrize("action", [ASK, DELETE])
def test_a_logged_out_bulk_delete_is_sent_to_login(site: Site, action: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = _post(site, action, {"csrf_token": token, "ids": "1"})

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")


def test_a_bulk_delete_logs_the_count_only(seeded: Site, caplog: pytest.LogCaptureFixture) -> None:
    selection = _selection(seeded, MONTH)

    with caplog.at_level(logging.INFO):
        _post(seeded, DELETE, selection)

    assert "Bulk delete: 4 deleted" in caplog.messages
    for private in ("EXAMPLE", "PAYMENT", "38.00", "3800"):
        assert private not in caplog.text


def test_twenty_thousand_matching_rows_are_deleted_in_one_quick_request(site: Site) -> None:
    site.start()
    insert_rows(site, [(date(2026, 11, 2), "EXAMPLE CAFE", 550, "purchase", "Other")] * 20_000)
    data = {**_selection(site, "/transactions?month=all", []), "all_matching": "1"}
    assert "Delete 20,000 transactions?" in visible_text(_post(site, ASK, data).text)

    started = time.perf_counter()
    response = _post(site, DELETE, data)
    elapsed = time.perf_counter() - started

    assert "bulk=deleted&n=20000" in response.headers["location"]
    assert elapsed < BUDGET_SECONDS


def test_an_empty_list_has_no_bulk_bar(seeded: Site) -> None:
    html = _page(seeded, "/transactions?month=2026-11&q=nothing+like+it")

    assert elements_with_testid(html, "bulk-bar") == []
    assert 'data-testid="select-all"' not in html


def test_twenty_thousand_matching_rows_change_in_one_quick_request(site: Site) -> None:
    site.start()
    insert_rows(site, [(date(2026, 11, 2), "EXAMPLE CAFE", 550, "purchase", "Other")] * 20_000)
    html = _page(site, "/transactions?month=all")
    data = {
        **hidden_fields(html, form_id="bulk-form"),
        "all_matching": "1",
        "bulk_category": _shopping(html),
    }

    started = time.perf_counter()
    response = site.client.post("/transactions/bulk-category", data=data, follow_redirects=False)
    elapsed = time.perf_counter() - started

    assert "bulk=moved&n=20000&skipped=0" in response.headers["location"]
    assert elapsed < BUDGET_SECONDS
