"""Editing date, amount, type and merchant through the real app: validation, the rename question,
revert, delete and the alias list."""

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, form_value, visible_text
from tests.support.site import Site, TxRow

ROWS: list[Row] = [
    ("2026-11-03", "SQ *JOES BARBERS HILLTON", "18.00"),
    ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
    ("2026-11-12", "SQ *EXAMPLE PROVIDORE HILLTON", "21.00"),
    ("2026-11-14", "SQ *EXAMPLE PROVIDORE NORTHTOWN", "9.00"),
]
HTMX = {"HX-Request": "true"}


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(ROWS)
    return site


def _row(site: Site, search: str) -> TxRow:
    return site.transactions(search=search)[0]


def _post(site: Site, row: TxRow, **overrides: str) -> Response:
    data = site.edit_form_data(row)
    data.update(overrides)
    response: Response = site.client.post(
        f"/transactions/{row.id}/edit", data=data, follow_redirects=False
    )
    return response


def test_logged_out_visitors_are_sent_to_login_from_every_new_route(site: Site) -> None:
    site.create_account()
    assert site.get("/transactions/1/delete").headers["location"] == "/login"
    token = form_value(site.client.get("/login").text, "csrf_token")
    for path in (
        "/transactions/1/edit",
        "/transactions/1/revert",
        "/transactions/1/delete",
        "/categories/aliases/1/delete",
    ):
        response = site.client.post(path, data={"csrf_token": token}, follow_redirects=False)
        assert (response.status_code, response.headers["location"]) == (303, "/login"), path


def test_revert_delete_and_alias_delete_need_a_csrf_token(seeded: Site) -> None:
    row = _row(seeded, "JOES")
    for path in (
        f"/transactions/{row.id}/revert",
        f"/transactions/{row.id}/delete",
        "/categories/aliases/1/delete",
    ):
        assert seeded.client.post(path, follow_redirects=False).status_code == 403, path


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"amount": "0"}, "Enter an amount greater than zero"),
        ({"amount": "-5"}, "Enter an amount greater than zero"),
        ({"amount": "abc"}, "Enter an amount greater than zero"),
        ({"amount": "1.234"}, "Enter an amount greater than zero"),
        ({"amount": ""}, "Enter an amount greater than zero"),
        ({"amount": "99999999999"}, "Amount is too large"),
        ({"date": "1999-12-31"}, "Date is out of range"),
        ({"date": "2099-01-01"}, "Date is out of range"),
        ({"date": "yesterday"}, "Enter a valid date"),
        ({"merchant": ""}, "Enter a merchant name"),
        ({"merchant": "x" * 300}, "Merchant name must be 1 to 255 characters"),
        ({"type": "gift"}, "Choose a type"),
    ],
)
def test_bad_input_is_refused_beside_the_field_and_nothing_changes(
    seeded: Site, overrides: dict[str, str], message: str
) -> None:
    row = _row(seeded, "JOES")
    for headers in ({}, HTMX):
        response = seeded.client.post(
            f"/transactions/{row.id}/edit",
            data={**seeded.edit_form_data(row), **overrides},
            headers=headers,
            follow_redirects=False,
        )
        assert response.status_code == 400
        assert message in visible_text(response.text)
    after = _row(seeded, "JOES")
    assert (after.amount, after.iso_date, after.merchant, after.edited) == (
        row.amount,
        row.iso_date,
        row.merchant,
        False,
    )


def test_the_drawer_has_the_new_fields_with_the_saved_values(seeded: Site) -> None:
    row = _row(seeded, "JOES")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    assert form_value(html, "date") == "2026-11-03"
    assert form_value(html, "amount") == "18.00"
    assert form_value(html, "merchant") == "JOES BARBERS"
    assert "Enter the amount as a positive number" in visible_text(html)
    assert elements_with_testid(html, "original") == []
    assert "Revert to original" not in html


def test_an_edited_transaction_shows_its_originals_and_can_be_reverted(seeded: Site) -> None:
    row = _row(seeded, "JOES")
    seeded.edit_transaction(row, amount="20.50", kind="Refund")

    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    original = elements_with_testid(html, "original")[0].text
    assert original == "Original: 03/11/2026 · $18.00 · Purchase · JOES BARBERS"
    assert "Revert to original" in visible_text(html)
    listed = _row(seeded, "JOES")
    assert (listed.edited, listed.kind, listed.amount) == (True, "Refund", "\u2212$20.50")

    token = form_value(html, "csrf_token")
    response = seeded.client.post(
        f"/transactions/{row.id}/revert",
        data={"csrf_token": token, "next": "/transactions?month=all"},
        headers=HTMX,
        follow_redirects=False,
    )
    assert response.headers["hx-redirect"] == "/transactions?month=all"
    reverted = _row(seeded, "JOES")
    assert (reverted.edited, reverted.kind, reverted.amount) == (False, "Purchase", "$18.00")


def test_changing_the_merchant_asks_first_and_the_wording_is_singular_for_one(
    seeded: Site,
) -> None:
    row = _row(seeded, "JOES")
    question = seeded.rename_merchant_prompt(row, "Barber Shop")
    assert (
        'Rename the transaction from JOES BARBERS, and future ones, to "Barber Shop"?' in question
    )
    assert "Just this transaction" in question
    assert _row(seeded, "JOES").merchant == "JOES BARBERS"
    assert seeded.client.get("/categories").text.count('data-testid="alias-row"') == 0


def test_the_rename_question_is_an_open_dialog_on_the_plain_page_and_closed_in_the_drawer(
    seeded: Site,
) -> None:
    row = _row(seeded, "JOES")
    data = {**seeded.edit_form_data(row), "merchant": "Barber Shop"}
    page = seeded.client.post(f"/transactions/{row.id}/edit", data=data, follow_redirects=False)
    drawer = seeded.client.post(
        f"/transactions/{row.id}/edit", data=data, headers=HTMX, follow_redirects=False
    )
    assert "<dialog data-modal open" in page.text
    assert "<dialog data-modal open" not in drawer.text
    assert "<dialog data-modal" in drawer.text


def test_an_answer_saves_and_an_unknown_answer_asks_again(seeded: Site) -> None:
    row = _row(seeded, "JOES")
    asked = _post(seeded, row, merchant="Barber Shop", rename="maybe")
    assert asked.status_code == 200
    assert _row(seeded, "JOES").merchant == "JOES BARBERS"
    answered = _post(seeded, row, merchant="Barber Shop", rename="one")
    assert answered.status_code == 303
    assert _row(seeded, "Barber").merchant == "Barber Shop"


def test_the_categories_page_lists_aliases_and_deleting_one_removes_only_the_alias(
    seeded: Site,
) -> None:
    page = seeded.client.get("/categories").text
    assert (
        "No merchant aliases yet. Renaming a merchant to rename future imports too creates one."
        in visible_text(page)
    )
    first = seeded.transactions(search="PROVIDORE")[0]
    seeded.edit_transaction(first, merchant="Hilltop Deli", rename_all=True)

    page = seeded.client.get("/categories").text
    [row] = elements_with_testid(page, "alias-row")
    assert (row.child_text("alias-from"), row.child_text("alias-to")) == (
        "EXAMPLE PROVIDORE",
        "Hilltop Deli",
    )
    response = seeded.client.post(
        "/categories/aliases/1/delete",
        data={"csrf_token": form_value(page, "csrf_token"), "next": "/categories"},
        follow_redirects=False,
    )
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    assert elements_with_testid(seeded.client.get("/categories").text, "alias-row") == []
    assert {r.merchant for r in seeded.transactions(search="PROVIDORE")} == {"Hilltop Deli"}


def test_deleting_a_transaction_asks_first_then_removes_it_even_a_repayment(seeded: Site) -> None:
    repayment = next(r for r in seeded.transactions() if r.kind == "Repayment")
    dialog = seeded.client.get(f"/transactions/{repayment.id}/delete", headers=HTMX).text
    assert "<html" not in dialog
    text = visible_text(dialog)
    assert "Delete this transaction?" in text
    assert "PAYMENT - THANK YOU" in text
    assert "This can't be undone. Importing the statement again brings it back." in text

    seeded.delete_transaction(repayment)

    assert [r for r in seeded.transactions() if r.kind == "Repayment"] == []
    assert seeded.client.get(f"/transactions/{repayment.id}/delete").status_code == 404
    assert seeded.client.get("/transactions/9999/delete").status_code == 404


def test_unknown_ids_answer_404_for_revert_delete_and_alias_delete(seeded: Site) -> None:
    token = form_value(seeded.client.get("/transactions").text, "csrf_token")
    for path in (
        "/transactions/9999/revert",
        "/transactions/9999/delete",
        "/categories/aliases/9999/delete",
    ):
        response = seeded.client.post(path, data={"csrf_token": token}, follow_redirects=False)
        assert response.status_code == 404, path
