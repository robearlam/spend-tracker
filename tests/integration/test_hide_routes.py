"""Hide from the edit drawer and page (PRD 004, ADR-011), through the real app."""

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, form_value, whole_forms_by_action
from tests.support.site import Site, TxRow

ROWS: list[Row] = [
    ("2026-11-03", "SQ *EXAMPLE BARBERS HILLTON", "18.00"),
    ("2026-11-04", "SQ *EXAMPLE PROVIDORE HILLTON", "38.00"),
]
HTMX = {"HX-Request": "true"}


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(ROWS)
    return site


def _newest(site: Site) -> TxRow:
    return site.transactions()[0]


def _token(site: Site) -> str:
    return form_value(site.client.get("/dashboard").text, "csrf_token")


def _post(site: Site, path: str, **data: str) -> int:
    response = site.client.post(
        path, data={"csrf_token": _token(site), **data}, follow_redirects=False
    )
    return int(response.status_code)


@pytest.mark.parametrize("headers", [{}, HTMX], ids=["page", "drawer"])
def test_the_hide_form_posts_only_the_token_and_the_way_back(
    seeded: Site, headers: dict[str, str]
) -> None:
    row = _newest(seeded)
    html = seeded.client.get(
        f"/transactions/{row.id}/edit?next=/transactions?month=all", headers=headers
    ).text

    [fields] = whole_forms_by_action(html, f"/transactions/{row.id}/hide")

    assert sorted(fields) == ["csrf_token", "next"]
    assert fields["next"] == "/transactions?month=all"
    [button] = elements_with_testid(html, "transaction-hide")
    assert (button.text, button.attrs["form"]) == ("Hide", "hide-form")


@pytest.mark.parametrize(
    ("asked", "location"),
    [
        ("/transactions?month=2026-11", "/transactions?month=2026-11"),
        ("https://example.com/", "/transactions"),
        ("//example.com/", "/transactions"),
        ("", "/transactions"),
    ],
)
def test_hide_goes_back_to_a_safe_next(seeded: Site, asked: str, location: str) -> None:
    row = _newest(seeded)
    response = seeded.client.post(
        f"/transactions/{row.id}/hide",
        data={"csrf_token": _token(seeded), "next": asked},
        follow_redirects=False,
    )

    assert (response.status_code, response.headers["location"]) == (303, location)


def test_hide_without_a_token_is_forbidden(seeded: Site) -> None:
    row = _newest(seeded)

    response = seeded.client.post(f"/transactions/{row.id}/hide", follow_redirects=False)

    assert response.status_code == 403
    assert len(seeded.transactions()) == 2


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")

    response = site.client.post(
        "/transactions/1/hide", data={"csrf_token": token}, follow_redirects=False
    )

    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_every_address_of_a_hidden_transaction_is_not_found(seeded: Site) -> None:
    row = _newest(seeded)
    path = f"/transactions/{row.id}"
    assert _post(seeded, f"{path}/hide") == 303

    assert seeded.get(f"{path}/edit").status_code == 404
    assert seeded.get(f"{path}/delete").status_code == 404
    for action in ("edit", "revert", "delete", "hide"):
        assert _post(seeded, f"{path}/{action}") == 404, action
    assert _post(seeded, f"/review/{row.id}", reviewed="1") == 404
    assert _post(seeded, f"/review/{row.id}/undo") == 404
    assert _post(seeded, "/review/group", transaction_ids=row.id, reviewed="1") == 404
    assert _post(seeded, "/review/group/undo", transaction_ids=row.id) == 404


def test_hiding_an_unknown_id_is_not_found(seeded: Site) -> None:
    assert _post(seeded, "/transactions/999/hide") == 404


def test_with_everything_hidden_every_page_shows_its_no_data_state(seeded: Site) -> None:
    [record] = seeded.import_history()

    for row in seeded.transactions():
        seeded.hide_from_drawer(row)

    assert seeded.import_done_spend(record) == "$0.00"
    assert "No spending to show yet" in seeded.visible_text("/dashboard")
    assert "No transactions yet" in seeded.visible_text("/transactions")
    assert "No insights yet" in seeded.visible_text("/insights")
    assert "No transactions yet" in seeded.visible_text("/settings")
    assert seeded.review_items() == []
    assert seeded.review_count() == 0
