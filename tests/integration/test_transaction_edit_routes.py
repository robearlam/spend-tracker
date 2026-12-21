"""The edit drawer's routes through the real app: the fragment and the page, saving, errors."""

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import (
    element_ids,
    elements_with_testid,
    form_value,
    select_options,
    textarea_value,
    visible_text,
)
from tests.support.site import Site, TxRow

ROWS: list[Row] = [
    ("2026-11-03", "SQ *JOES BARBERS HILLTON", "18.00"),
    ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
]
HTMX = {"HX-Request": "true"}


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(ROWS)
    return site


def _row(site: Site, kind: str) -> TxRow:
    return next(row for row in site.transactions() if row.kind == kind)


def _form(site: Site, row: TxRow, **overrides: str) -> dict[str, str]:
    html = site.client.get(f"/transactions/{row.id}/edit", follow_redirects=False).text
    data = {
        "csrf_token": form_value(html, "csrf_token"),
        "next": "/transactions?month=all",
        "category_id": next(
            value for value, _, selected in select_options(html, "category_id") if selected
        ),
        "rule_keyword": form_value(html, "rule_keyword"),
        "remember_rule": "on",
    }
    data.update(overrides)
    if "note" in overrides:
        data["note_included"] = "1"  # the drawer always sends its note field
    return {key: value for key, value in data.items() if value != "<absent>"}


def test_a_logged_out_visitor_is_sent_to_login_from_the_edit_routes(site: Site) -> None:
    site.create_account()
    assert site.get("/transactions/1/edit").headers["location"] == "/login"
    token = form_value(site.client.get("/login").text, "csrf_token")
    response = site.client.post(
        "/transactions/1/edit", data={"csrf_token": token}, follow_redirects=False
    )
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_saving_without_a_token_is_forbidden(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    data = _form(seeded, row)
    del data["csrf_token"]
    response = seeded.client.post(f"/transactions/{row.id}/edit", data=data, follow_redirects=False)
    assert response.status_code == 403


def test_a_plain_request_gets_the_full_page_and_an_htmx_request_gets_the_drawer(
    seeded: Site,
) -> None:
    row = _row(seeded, "Purchase")
    page = seeded.client.get(f"/transactions/{row.id}/edit?next=/transactions")
    drawer = seeded.client.get(f"/transactions/{row.id}/edit?next=/transactions", headers=HTMX)

    assert page.status_code == drawer.status_code == 200
    assert "<html" in page.text
    assert "<html" not in drawer.text
    assert 'role="dialog"' in drawer.text
    assert 'role="dialog"' not in page.text
    assert "hx-post" in drawer.text
    assert "hx-post" not in page.text
    for html in (page.text, drawer.text):
        assert elements_with_testid(html, "edit-description")[0].text == "SQ *JOES BARBERS HILLTON"
        assert elements_with_testid(html, "edit-amount")[0].text == "$18.00"
        assert "03/11/2026 · Purchase" in visible_text(html)


def test_the_drawer_lists_the_categories_with_the_current_one_selected(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    options = select_options(html, "category_id")
    assert len(options) == 13
    assert [label for _, label, selected in options if selected] == ["Other"]
    assert 'data-original-name="Other"' in html
    assert "Choose a category" not in html


def test_the_rule_offer_is_prefilled_with_the_merchant_and_checked(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    assert form_value(html, "rule_keyword") == "JOES BARBERS"
    checkbox = html.split('name="remember_rule"', 1)[1].split(">", 1)[0]
    assert checkbox.endswith(" checked")
    text = visible_text(html)
    assert "Always categorise descriptions containing this keyword as" in text
    assert "Applies to future imports. Shorten the keyword to match more descriptions." in text
    assert "Untick for Just this once" in text
    assert "Note (optional)" in text


def test_a_refund_shows_the_refund_wording_and_a_minus_amount(seeded: Site) -> None:
    row = _row(seeded, "Refund")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    assert "05/11/2026 · Refund" in visible_text(html)
    assert elements_with_testid(html, "edit-amount")[0].text == "\u2212$15.00"


def test_the_existing_note_is_shown(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    seeded.edit_transaction(row, category="Other", note="for the wedding")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    assert textarea_value(html, "note") == "for the wedding"


def test_a_repayment_has_an_edit_page_and_a_missing_transaction_does_not(seeded: Site) -> None:
    repayment = _row(seeded, "Repayment")
    page = seeded.client.get(f"/transactions/{repayment.id}/edit")
    assert page.status_code == 200
    assert "Repayment" in visible_text(page.text)
    assert seeded.client.get("/transactions/9999/edit").status_code == 404
    token = form_value(seeded.client.get("/transactions").text, "csrf_token")
    response = seeded.client.post(
        "/transactions/9999/edit",
        data={"csrf_token": token, "category_id": "1"},
        follow_redirects=False,
    )
    assert response.status_code == 404


def test_saving_redirects_to_next_and_changes_the_category_and_the_rule(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    shopping = {
        label: value
        for value, label, _ in select_options(
            seeded.client.get(f"/transactions/{row.id}/edit").text, "category_id"
        )
    }["Shopping"]

    response = seeded.client.post(
        f"/transactions/{row.id}/edit",
        data=_form(seeded, row, category_id=shopping),
        follow_redirects=False,
    )

    assert (response.status_code, response.headers["location"]) == (
        303,
        "/transactions?month=all",
    )
    assert _row(seeded, "Purchase").category == "Shopping"
    assert [(r.keyword, r.category) for r in seeded.rules() if r.source == "Yours"] == [
        ("JOES BARBERS", "Shopping")
    ]


def test_an_htmx_save_answers_with_an_hx_redirect(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    response = seeded.client.post(
        f"/transactions/{row.id}/edit",
        data=_form(seeded, row),
        headers=HTMX,
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert response.headers["hx-redirect"] == "/transactions?month=all"


@pytest.mark.parametrize(
    ("sent", "expected"),
    [
        ("/transactions?month=2026-11&page=2", "/transactions?month=2026-11&page=2"),
        ("//evil.example/transactions", "/transactions"),
        ("https://evil.example/", "/transactions"),
        ("/dashboard", "/transactions"),
        ("/transactions\\evil", "/transactions"),
        ("/transactionsfoo", "/transactions"),
        ("/transactions/../dashboard", "/transactions"),
        ("", "/transactions"),
    ],
)
def test_next_only_ever_points_back_into_the_transactions_list(
    seeded: Site, sent: str, expected: str
) -> None:
    row = _row(seeded, "Purchase")
    response = seeded.client.post(
        f"/transactions/{row.id}/edit", data=_form(seeded, row, next=sent), follow_redirects=False
    )
    assert response.headers["location"] == expected


def test_an_unchanged_category_creates_no_rule_and_saves_the_note(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    seeded.client.post(
        f"/transactions/{row.id}/edit",
        data=_form(seeded, row, note="hello"),
        follow_redirects=False,
    )
    assert not [r for r in seeded.rules() if r.source == "Yours"]
    assert _row(seeded, "Purchase").note == "hello"


def test_an_absent_note_keeps_the_note_and_an_empty_one_clears_it(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    seeded.edit_transaction(row, category="Other", note="keep")
    seeded.edit_transaction(row, category="Other")
    assert _row(seeded, "Purchase").note == "keep"
    seeded.client.post(
        f"/transactions/{row.id}/edit", data=_form(seeded, row, note=""), follow_redirects=False
    )
    assert _row(seeded, "Purchase").note == ""


def test_an_unknown_category_redisplays_the_form_with_the_message(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    for headers in ({}, HTMX):
        response = seeded.client.post(
            f"/transactions/{row.id}/edit",
            data=_form(seeded, row, category_id="9999", note="typed"),
            headers=headers,
            follow_redirects=False,
        )
        assert response.status_code == 400
        assert "Choose a category" in visible_text(response.text)
        assert textarea_value(response.text, "note") == "typed"
    assert _row(seeded, "Purchase").note == ""


def test_a_rejected_category_shows_an_empty_choice_not_the_saved_one(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    for headers in ({}, HTMX):
        response = seeded.client.post(
            f"/transactions/{row.id}/edit",
            data=_form(seeded, row, category_id="9999"),
            headers=headers,
            follow_redirects=False,
        )
        assert response.status_code == 400
        assert [
            (value, label)
            for value, label, selected in select_options(response.text, "category_id")
            if selected
        ] == [("", "Choose a category")]


def test_the_keyword_input_is_limited_and_a_longer_one_is_refused(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    drawer = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX)
    assert 'id="rule_keyword"' in drawer.text
    assert drawer.text.count('maxlength="255"') >= 1

    other = next(
        value
        for value, label, _ in select_options(drawer.text, "category_id")
        if label == "Shopping"
    )
    response = seeded.client.post(
        f"/transactions/{row.id}/edit",
        data=_form(seeded, row, category_id=other, rule_keyword="K" * 256),
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Keyword must be 255 characters or fewer" in visible_text(response.text)
    assert _row(seeded, "Purchase").category == "Other"
    assert not [r for r in seeded.rules() if r.source == "Yours"]


def test_a_missing_or_garbled_category_is_refused_too(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    for value in ("", "banana", "<absent>"):
        response = seeded.client.post(
            f"/transactions/{row.id}/edit",
            data=_form(seeded, row, category_id=value),
            follow_redirects=False,
        )
        assert response.status_code == 400, value


def test_the_drawer_ids_are_unique(seeded: Site) -> None:
    row = _row(seeded, "Purchase")
    html = seeded.client.get(f"/transactions/{row.id}/edit", headers=HTMX).text
    assert {"drawer-title", "category_id", "rule_keyword", "note"} <= element_ids(html)
