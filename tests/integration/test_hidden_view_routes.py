"""The "Show hidden" view and Unhide (PRD 004, ADR-011), through the real app."""

from datetime import date, timedelta

import pytest

from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    form_by_action,
    form_value,
    link_href,
    rel_href,
    visible_text,
)
from tests.support.rows import insert_rows
from tests.support.site import Site

HIDDEN_PATH = "/transactions/hidden"
ROWS: list[Row] = [
    ("2026-11-03", "EXAMPLE NOODLE HOUSE", "38.50"),
    ("2026-11-04", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-05", "PAYMENT - THANK YOU", "-100.00"),
]


def _token(site: Site) -> str:
    return form_value(site.client.get("/dashboard").text, "csrf_token")


def _post(site: Site, path: str, **data: str) -> tuple[int, str]:
    response = site.client.post(
        path, data={"csrf_token": _token(site), **data}, follow_redirects=False
    )
    return int(response.status_code), str(response.headers.get("location", ""))


def _hide_everything(site: Site) -> None:
    for row in site.transactions():
        site.hide_from_drawer(row)


def _hide_many(site: Site, count: int) -> None:
    """``count`` rows on consecutive days, ids 1 to ``count``, all hidden."""
    insert_rows(
        site,
        [
            (date(2026, 1, 1) + timedelta(days=n), f"EXAMPLE SHOP {n}", 100, "purchase", "Other")
            for n in range(count)
        ],
    )
    ids = ".".join(str(number) for number in range(1, count + 1))
    status, _ = _post(site, "/review/hide", transaction_ids=ids)
    assert status == 303


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start(date_format="MM/DD/YYYY")
    builders.import_rows(ROWS)
    return site


@pytest.mark.parametrize(
    "query", ["", "?month=2026-11", "?month=2026-11&q=nothing-matches", "?month=2026-10"]
)
def test_the_list_always_links_to_the_hidden_view(seeded: Site, query: str) -> None:
    assert seeded.link_target(f"/transactions{query}", "Show hidden") == HIDDEN_PATH


def test_the_link_is_there_before_anything_is_imported(site: Site) -> None:
    site.start()

    html = site.client.get("/transactions").text

    assert "No transactions yet" in visible_text(html)
    assert link_href(html, "Show hidden") == HIDDEN_PATH


def test_rows_show_sign_tag_dash_date_and_an_unhide_form(seeded: Site) -> None:
    _hide_everything(seeded)

    html = seeded.client.get(HIDDEN_PATH).text

    repayment, refund, purchase = elements_with_testid(html, "hidden-row")
    assert [row.times for row in (repayment, refund, purchase)] == [
        [("2026-11-05", "11/05/2026")],
        [("2026-11-04", "11/04/2026")],
        [("2026-11-03", "11/03/2026")],
    ]
    assert (repayment.child_text("category"), repayment.child_text("amount")) == ("—", "$100.00")
    assert "Repayment · not counted" in repayment.text
    assert refund.child_text("amount") == "\N{MINUS SIGN}$15.00"
    assert "Refund" in refund.text
    assert purchase.child_text("amount") == "$38.50"
    assert purchase.child_text("description") == "EXAMPLE NOODLE HOUSE"
    action = f"/transactions/{purchase.attrs['data-id']}/unhide"
    fields = form_by_action(html, action)
    assert sorted(fields) == ["csrf_token", "page"]
    assert fields["page"] == "1"
    start = html.index(f'action="{action}"')
    form = html[html.rindex("<form", 0, start) : html.index("</form>", start)]
    assert 'method="post"' in form
    assert "hx-" not in form


def test_the_view_pages_and_ignores_the_list_filters(site: Site) -> None:
    site.start()
    _hide_many(site, TRANSACTIONS_PAGE_SIZE + 1)

    first = site.client.get(f"{HIDDEN_PATH}?month=2026-11&q=nothing&category=1&type=refund").text
    second = site.client.get(f"{HIDDEN_PATH}?page=2").text

    assert len(elements_with_testid(first, "hidden-row")) == TRANSACTIONS_PAGE_SIZE
    assert rel_href(first, "next") == f"{HIDDEN_PATH}?page=2"
    assert rel_href(first, "prev") is None
    assert len(elements_with_testid(second, "hidden-row")) == 1
    assert rel_href(second, "prev") == HIDDEN_PATH
    for asked in ("99", "abc", "0"):
        assert site.get(f"{HIDDEN_PATH}?page={asked}").status_code == 200
    assert len(elements_with_testid(site.client.get(f"{HIDDEN_PATH}?page=99").text, "range")) == 1


def test_unhide_goes_back_to_the_page_it_was_pressed_on(site: Site) -> None:
    site.start()
    _hide_many(site, TRANSACTIONS_PAGE_SIZE + 2)

    # id 1 is the oldest, so it is on page 2 (with id 2)
    assert _post(site, "/transactions/1/unhide", page="2") == (303, f"{HIDDEN_PATH}?page=2")
    assert _post(site, "/transactions/52/unhide", page="1") == (303, HIDDEN_PATH)


def test_unhiding_the_only_row_of_the_last_page_lands_on_the_earlier_one(site: Site) -> None:
    site.start()
    _hide_many(site, TRANSACTIONS_PAGE_SIZE + 1)

    response = site.client.post(
        "/transactions/1/unhide",
        data={"csrf_token": _token(site), "page": "2"},
        follow_redirects=True,
    )

    assert len(elements_with_testid(response.text, "hidden-row")) == TRANSACTIONS_PAGE_SIZE


@pytest.mark.parametrize("which", ["unknown", "visible"])
def test_unhiding_what_is_not_hidden_is_not_found(seeded: Site, which: str) -> None:
    wanted = "999" if which == "unknown" else seeded.transactions()[0].id

    status, _ = _post(seeded, f"/transactions/{wanted}/unhide")

    assert status == 404
    assert len(seeded.transactions()) == len(ROWS)


def test_unhide_without_a_token_is_forbidden(seeded: Site) -> None:
    row = seeded.transactions()[0]
    seeded.hide_from_drawer(row)

    response = seeded.client.post(f"/transactions/{row.id}/unhide", follow_redirects=False)

    assert response.status_code == 403
    assert [hidden.id for hidden in seeded.hidden_transactions()] == [row.id]


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    view = site.get(HIDDEN_PATH)
    post = site.client.post(
        "/transactions/1/unhide", data={"csrf_token": token}, follow_redirects=False
    )

    assert (view.status_code, view.headers["location"]) == (303, "/login")
    assert (post.status_code, post.headers["location"]) == (303, "/login")


def test_a_row_categorised_by_a_rule_while_hidden_does_not_return_to_review(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(
        [
            ("2026-11-02", "ACME WIDGETS PTY", "45.00"),
            ("2026-11-09", "ACME WIDGETS PTY", "46.00"),
        ]
    )
    newer, older = site.transactions("2026-11")
    site.hide_from_drawer(older)
    site.edit_transaction(newer, category="Shopping")
    [hidden] = site.hidden_transactions()

    site.unhide(hidden)

    assert [row.category for row in site.transactions("2026-11")] == ["Shopping", "Shopping"]
    assert site.review_items() == []
