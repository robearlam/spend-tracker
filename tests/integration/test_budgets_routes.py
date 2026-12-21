"""Budgets through the real app: the Categories & Rules field, the Insights card, suggestions."""

from collections.abc import Mapping

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    form_by_action,
    form_value,
    labelled_inputs,
    link_href,
    visible_text,
)
from tests.support.site import Site
from tests.support.starter import starter

GROCER = f"{starter('groceries').keyword} 1234 SYDNEY"  # a shipped starter rule's merchant

HTMX = {"HX-Request": "true"}
BAD = "Enter an amount greater than zero"
MONTHS = ["2026-08", "2026-09", "2026-10"]
ROWS: list[Row] = [
    *[(f"{month}-10", GROCER, "700.00") for month in MONTHS],
    *[(f"{month}-12", "EXAMPLE CAFE", "40.00") for month in MONTHS],
]


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


@pytest.fixture
def groceries(started: Site, builders: Builders) -> Site:
    """Three months of Groceries at $700 and a small Other spend."""
    builders.import_rows(ROWS)
    return started


def _page(site: Site, path: str = "/categories") -> str:
    return str(site.client.get(path, follow_redirects=False).text)


def _category_id(site: Site, name: str) -> str:
    for row in elements_with_testid(_page(site), "category-row"):
        if row.child_text("category-name") == name:
            return row.attrs["data-category-id"]
    raise AssertionError(name)


def _field(site: Site, name: str) -> str:
    """What the budget field of a category shows on Categories & Rules."""
    return labelled_inputs(_page(site), "amount")[f"Monthly budget for {name}"]


def _post(
    site: Site, path: str, data: Mapping[str, str], headers: dict[str, str] | None = None
) -> Response:
    token = form_value(_page(site), "csrf_token")
    response: Response = site.client.post(
        path, data={"csrf_token": token, **data}, headers=headers, follow_redirects=False
    )
    return response


# -- the gates -----------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/budgets", "/budgets/1"])
def test_a_logged_out_post_is_sent_to_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")
    response = site.client.post(path, data={"csrf_token": token}, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", ["/budgets", "/budgets/1"])
def test_every_post_needs_a_csrf_token(started: Site, path: str) -> None:
    response = started.client.post(path, data={"amount": "5"}, follow_redirects=False)
    assert response.status_code == 403


def test_an_unknown_category_is_not_found(started: Site) -> None:
    assert _post(started, "/budgets/9999", {"amount": "5"}).status_code == 404
    assert _post(started, "/budgets/9999", {"amount": "5"}, HTMX).status_code == 404


# -- the Categories & Rules field ----------------------------------------------------------------


def test_every_category_has_a_budget_field_other_included(started: Site) -> None:
    html = _page(started)
    fields = labelled_inputs(html, "amount")
    assert len(fields) == 13
    assert "Monthly budget for Other" in fields
    assert set(fields.values()) == {""}
    assert "Monthly budget is optional" in visible_text(html)


def test_the_field_shows_the_accounts_currency_symbol(site: Site) -> None:
    site.start(currency="GBP")
    assert "£" in visible_text(_page(site))


def test_a_plain_post_sets_changes_and_clears_a_budget(started: Site) -> None:
    category = _category_id(started, "Groceries")
    set_ = _post(started, f"/budgets/{category}", {"amount": "600", "next": "/categories"})
    assert (set_.status_code, set_.headers["location"]) == (303, "/categories")
    assert _field(started, "Groceries") == "600"

    _post(started, f"/budgets/{category}", {"amount": "1,234.5"})
    assert _field(started, "Groceries") == "1234.50"

    cleared = _post(started, f"/budgets/{category}", {"amount": ""})
    assert cleared.status_code == 303
    assert _field(started, "Groceries") == ""


def test_the_redirect_only_goes_to_a_categories_page_on_this_site(started: Site) -> None:
    category = _category_id(started, "Groceries")
    inside = _post(started, f"/budgets/{category}", {"amount": "5", "next": "/categories?q=x"})
    outside = _post(started, f"/budgets/{category}", {"amount": "5", "next": "https://evil.test/"})
    assert inside.headers["location"] == "/categories?q=x"
    assert outside.headers["location"] == "/categories"


def test_an_htmx_post_answers_with_the_field_alone(started: Site) -> None:
    category = _category_id(started, "Groceries")
    response = _post(started, f"/budgets/{category}", {"amount": "600"}, HTMX)
    assert response.status_code == 200
    assert "<html" not in response.text
    assert labelled_inputs(response.text, "amount") == {"Monthly budget for Groceries": "600"}
    assert form_by_action(response.text, f"/budgets/{category}")["amount"] == "600"
    assert _field(started, "Groceries") == "600"


def test_an_htmx_clear_answers_with_an_empty_field(started: Site) -> None:
    category = _category_id(started, "Groceries")
    _post(started, f"/budgets/{category}", {"amount": "600"})
    response = _post(started, f"/budgets/{category}", {"amount": ""}, HTMX)
    assert labelled_inputs(response.text, "amount") == {"Monthly budget for Groceries": ""}


@pytest.mark.parametrize(
    ("typed", "message"),
    [
        ("0", BAD),
        ("abc", BAD),
        ("-5", BAD),
        ("$5", BAD),
        ("5.123", BAD),
        ("10000000", "Amount is too large"),
    ],
)
def test_a_bad_amount_is_refused_with_a_hint_and_the_typed_value_kept(
    started: Site, typed: str, message: str
) -> None:
    category = _category_id(started, "Groceries")
    _post(started, f"/budgets/{category}", {"amount": "600"})

    plain = _post(started, f"/budgets/{category}", {"amount": typed})
    assert plain.status_code == 400
    assert message in visible_text(plain.text)
    assert labelled_inputs(plain.text, "amount")["Monthly budget for Groceries"] == typed

    htmx = _post(started, f"/budgets/{category}", {"amount": typed}, HTMX)
    assert htmx.status_code == 400
    assert visible_text(htmx.text).count(message) == 1
    assert labelled_inputs(htmx.text, "amount") == {"Monthly budget for Groceries": typed}
    assert _field(started, "Groceries") == "600"  # nothing changed


@pytest.mark.parametrize("typed", ["600", "abc"])
def test_an_htmx_cell_keeps_the_page_it_came_from_for_a_later_plain_submit(
    started: Site, typed: str
) -> None:
    category = _category_id(started, "Groceries")
    page = "/categories?q=x&source=starter&page=2"
    response = _post(started, f"/budgets/{category}", {"amount": typed, "next": page}, HTMX)
    assert response.status_code == (200 if typed == "600" else 400)
    assert form_by_action(response.text, f"/budgets/{category}")["next"] == page

    later = _post(started, f"/budgets/{category}", {"amount": "700", "next": page})
    assert later.headers["location"] == page


@pytest.mark.parametrize("next_url", ["https://x.test/", "//x.test/categories", ""])
def test_an_htmx_cell_never_carries_a_hostile_next(started: Site, next_url: str) -> None:
    category = _category_id(started, "Groceries")
    for typed in ("600", "abc"):
        response = _post(started, f"/budgets/{category}", {"amount": typed, "next": next_url}, HTMX)
        assert form_by_action(response.text, f"/budgets/{category}")["next"] == "/categories"


def test_the_budget_cell_drops_a_second_request_and_has_an_id_to_keep_focus(
    started: Site,
) -> None:
    html = _page(started)
    category = _category_id(started, "Groceries")
    assert 'hx-sync="this:drop"' in html
    assert f'id="budget-{category}-amount"' in html
    cell = _post(started, f"/budgets/{category}", {"amount": "abc"}, HTMX).text
    assert f'id="budget-{category}-amount"' in cell
    assert 'hx-sync="this:drop"' in cell


def test_the_budget_field_is_marked_to_swap_a_refusal_in_and_save_on_leaving(
    started: Site,
) -> None:
    html = _page(started)
    category = _category_id(started, "Groceries")
    assert f'hx-post="/budgets/{category}"' in html
    assert 'hx-trigger="change, submit"' in html
    assert "data-swap-errors" in html


# -- the Insights card ---------------------------------------------------------------------------


def _rows(site: Site, month: str = "2026-10") -> dict[str, str]:
    html = _page(site, f"/insights?month={month}")
    return {
        row.child_text("budget-name"): row.text for row in elements_with_testid(html, "budget-row")
    }


def test_with_no_budgets_the_card_says_so_and_links_to_categories(groceries: Site) -> None:
    html = _page(groceries, "/insights?month=2026-10")
    assert elements_with_testid(html, "budget-row") == []
    empty = elements_with_testid(html, "budgets-empty")[0]
    assert empty.text.startswith("No budgets set.")
    assert link_href(html, "Set a monthly budget") == "/categories"
    assert link_href(html, "Edit budgets") == "/categories"


def test_the_card_shows_left_and_over_budget_rows_in_category_order(groceries: Site) -> None:
    groceries.set_budget("Groceries", "600")
    groceries.set_budget("Other", "100")
    html = _page(groceries, "/insights?month=2026-10")
    rows = elements_with_testid(html, "budget-row")
    assert [row.child_text("budget-name") for row in rows] == ["Groceries", "Other"]
    groceries_row, other_row = rows
    assert groceries_row.child_text("budget-over") == "$100 over budget"
    assert "$700 of $600" in groceries_row.text
    assert "bg-ui-warning-soft" in groceries_row.attrs["class"]
    assert other_row.child_text("budget-left") == "$60 left"
    assert "$40 of $100" in other_row.text
    assert "bg-ui-warning-soft" not in other_row.attrs["class"]


def test_a_bar_is_as_wide_as_the_share_spent_and_stops_at_a_hundred(groceries: Site) -> None:
    groceries.set_budget("Groceries", "600")
    groceries.set_budget("Other", "80")
    html = _page(groceries, "/insights?month=2026-10")
    assert 'data-percent="100"' in html
    assert 'data-percent="50"' in html
    assert "style=" not in html


def test_spending_exactly_the_budget_is_not_over_budget(groceries: Site) -> None:
    groceries.set_budget("Groceries", "700")
    row = elements_with_testid(_page(groceries, "/insights?month=2026-10"), "budget-row")[0]
    assert row.child_text("budget-over") == ""
    assert row.child_text("budget-left") == "$0 left"
    groceries.set_budget("Groceries", "699.99")
    row = elements_with_testid(_page(groceries, "/insights?month=2026-10"), "budget-row")[0]
    assert row.child_text("budget-over") == "$0.01 over budget"


def test_the_card_works_with_less_than_three_months_of_data(
    started: Site, builders: Builders
) -> None:
    builders.import_rows([("2026-10-10", GROCER, "50.00")])
    started.set_budget("Groceries", "100")
    html = _page(started, "/insights")
    assert "Import at least 3 months of statements for recommendations" in visible_text(html)
    assert _rows(started)["Groceries"].endswith("$50 of $100")
    assert elements_with_testid(html, "suggest-budgets")


def test_a_budget_on_a_category_with_a_negative_month_total_is_on_track(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [("2026-10-03", "EXAMPLE SHOP", "10.00"), ("2026-10-04", "EXAMPLE SHOP", "-30.00")],
        teach={"EXAMPLE SHOP": "Shopping"},
    )
    started.set_budget("Shopping", "5")
    row = elements_with_testid(_page(started, "/insights"), "budget-row")[0]
    assert row.child_text("budget-over") == ""
    assert 'data-percent="0"' in _page(started, "/insights")


def test_the_dashboard_and_insights_list_the_same_over_budget_categories(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [
            ("2026-10-03", GROCER, "700.00"),
            ("2026-10-04", "EXAMPLE DINER", "200.00"),
            ("2026-10-05", "EXAMPLE SHOP", "50.00"),
        ],
        teach={"EXAMPLE DINER": "Eating Out & Takeaway", "EXAMPLE SHOP": "Shopping"},
    )
    started.set_budget("Groceries", "600")
    started.set_budget("Eating Out & Takeaway", "200")
    started.set_budget("Shopping", "49.99")
    dashboard = _page(started, "/dashboard?month=2026-10")
    insights = _page(started, "/insights?month=2026-10")
    on_dashboard = [
        row.child_text("category-name")
        for row in elements_with_testid(dashboard, "category-row")
        if row.child_text("budget-over")
    ]
    on_insights = [
        row.child_text("budget-name")
        for row in elements_with_testid(insights, "budget-row")
        if row.child_text("budget-over")
    ]
    assert sorted(on_dashboard) == sorted(on_insights) == ["Groceries", "Shopping"]


# -- Suggest budgets -----------------------------------------------------------------------------


def _suggestions(site: Site, month: str = "2026-10") -> dict[str, str]:
    return site.suggest_budgets(month)


def test_suggest_mode_lists_a_row_per_category_with_spending_and_saves_nothing(
    groceries: Site,
) -> None:
    assert _suggestions(groceries) == {"Groceries": "$630", "Other": "$40"}
    assert _field(groceries, "Groceries") == ""
    html = _page(groceries, "/insights?month=2026-10&suggest=1")
    values = labelled_inputs(html, "amount")
    assert values == {"Monthly budget for Groceries": "630", "Monthly budget for Other": "40"}
    assert "Save budgets" in visible_text(html)
    assert link_href(html, "Cancel") == "/insights?month=2026-10"
    assert elements_with_testid(html, "suggest-budgets") == []


def test_a_row_shows_the_current_budget(groceries: Site) -> None:
    groceries.set_budget("Groceries", "650")
    html = _page(groceries, "/insights?month=2026-10&suggest=1")
    assert "Current $650" in visible_text(html)


def test_suggest_mode_with_nothing_to_suggest_says_so(started: Site, builders: Builders) -> None:
    builders.import_rows([("2026-10-10", "PAYMENT - THANK YOU", "-50.00")])
    html = _page(started, "/insights?suggest=1")
    assert "No spending to base suggestions on yet." in visible_text(html)
    assert "Save budgets" not in visible_text(html)


def _save(
    site: Site, rows: list[tuple[str, str]], next_url: str = "/insights?month=2026-10"
) -> Response:
    """Post the Suggest budgets form: one category id and one amount per row."""
    data = {
        "csrf_token": form_value(_page(site), "csrf_token"),
        "next": next_url,
        "category_id": [_category_id(site, name) for name, _ in rows],
        "amount": [amount for _, amount in rows],
    }
    response: Response = site.client.post("/budgets", data=data, follow_redirects=False)
    return response


def test_saving_the_suggestions_sets_the_budgets_and_returns_to_the_card(groceries: Site) -> None:
    response = _save(groceries, [("Groceries", "630"), ("Other", "45.50")])
    assert (response.status_code, response.headers["location"]) == (303, "/insights?month=2026-10")
    assert _field(groceries, "Groceries") == "630"
    assert _field(groceries, "Other") == "45.50"


def test_blank_rows_are_skipped_and_never_clear_a_budget(groceries: Site) -> None:
    groceries.set_budget("Other", "75")
    _save(groceries, [("Groceries", "630"), ("Other", "")])
    assert _field(groceries, "Groceries") == "630"
    assert _field(groceries, "Other") == "75"


def test_a_bad_row_refuses_the_whole_save_and_keeps_every_typed_value(groceries: Site) -> None:
    response = _save(groceries, [("Groceries", "630"), ("Other", "abc")])
    assert response.status_code == 400
    assert BAD in visible_text(response.text)
    assert visible_text(response.text).count(BAD) == 1
    assert labelled_inputs(response.text, "amount") == {
        "Monthly budget for Groceries": "630",
        "Monthly budget for Other": "abc",
    }
    assert "Save budgets" in visible_text(response.text)
    assert _field(groceries, "Groceries") == ""  # nothing was saved


STALE = "Some categories in this form no longer exist. Check the amounts and save again."


def _budget_rows(site: Site) -> dict[str, str]:
    return {name: value for name, value in labelled_inputs(_page(site), "amount").items() if value}


def _post_raw(
    site: Site, ids: list[str], amounts: list[str], next_url: str = "/insights?month=2026-10"
) -> Response:
    data = {
        "csrf_token": form_value(_page(site), "csrf_token"),
        "next": next_url,
        "category_id": ids,
        "amount": amounts,
    }
    response: Response = site.client.post("/budgets", data=data, follow_redirects=False)
    return response


@pytest.mark.parametrize(
    "bad_id",
    ["999999", "abc", "-1", "1.5", "", " ", "\u0661\u0662", "9" * 5000, "1" * 19],
)
def test_a_stale_or_forged_id_refuses_the_save_and_says_so(groceries: Site, bad_id: str) -> None:
    real = _category_id(groceries, "Groceries")
    response = _post_raw(groceries, [real, bad_id], ["630", "50"])
    assert response.status_code == 400
    text = visible_text(response.text)
    assert STALE in text
    assert text.count(STALE) == 1
    assert elements_with_testid(response.text, "suggest-form-error")
    assert "630" in labelled_inputs(response.text, "amount").values()
    assert _budget_rows(groceries) == {}  # nothing was saved


def test_a_row_error_and_the_stale_message_show_together(groceries: Site) -> None:
    real = _category_id(groceries, "Groceries")
    other = _category_id(groceries, "Other")
    response = _post_raw(groceries, [real, other, "999999"], ["630", "abc", "50"])
    assert response.status_code == 400
    text = visible_text(response.text)
    assert STALE in text
    assert text.count(BAD) == 1
    assert labelled_inputs(response.text, "amount") == {
        "Monthly budget for Groceries": "630",
        "Monthly budget for Other": "abc",
    }
    assert _budget_rows(groceries) == {}


def test_a_stale_id_alone_with_no_other_error_keeps_every_typed_value(groceries: Site) -> None:
    real = _category_id(groceries, "Groceries")
    other = _category_id(groceries, "Other")
    response = _post_raw(groceries, [real, other, "999999"], ["630", "45.50", "50"])
    assert response.status_code == 400
    assert labelled_inputs(response.text, "amount") == {
        "Monthly budget for Groceries": "630",
        "Monthly budget for Other": "45.50",
    }


@pytest.mark.parametrize("bad_id", ["999999", "abc", "9" * 5000])
def test_a_blank_amount_on_a_bad_id_is_still_skipped(groceries: Site, bad_id: str) -> None:
    real = _category_id(groceries, "Groceries")
    response = _post_raw(groceries, [real, bad_id], ["630", ""])
    assert (response.status_code, response.headers["location"]) == (303, "/insights?month=2026-10")
    assert _budget_rows(groceries) == {"Monthly budget for Groceries": "630"}


def test_the_suggest_form_is_kept_across_an_htmx_swap_and_has_no_message_when_fine(
    groceries: Site,
) -> None:
    html = _page(groceries, "/insights?month=2026-10&suggest=1")
    assert 'id="suggest-form"' in html
    assert "hx-preserve" in html
    assert elements_with_testid(html, "suggest-form-error") == []


def test_the_save_redirect_only_goes_to_an_insights_page_on_this_site(groceries: Site) -> None:
    outside = _save(groceries, [("Groceries", "630")], "https://evil.test/")
    assert outside.headers["location"] == "/insights"
    elsewhere = _save(groceries, [("Groceries", "630")], "/dashboard")
    assert elsewhere.headers["location"] == "/insights"


def test_deleting_a_category_removes_its_budget_and_renaming_keeps_it(groceries: Site) -> None:
    groceries.set_budget("Shopping", "50")
    groceries.set_budget("Fun & Entertainment", "20")
    groceries.rename_category("Shopping", "Treats")
    assert _field(groceries, "Treats") == "50"
    groceries.delete_category("Fun & Entertainment")
    assert "Monthly budget for Fun & Entertainment" not in labelled_inputs(
        _page(groceries), "amount"
    )
    assert list(_rows(groceries)) == ["Treats"]
