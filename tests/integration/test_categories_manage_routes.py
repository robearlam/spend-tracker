"""Managing categories and rules through the real app: add, rename, delete, order, rule edits."""

import re

import pytest
from httpx import Response

from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    form_value,
    select_options,
    visible_text,
)
from tests.support.site import Site
from tests.support.starter import starter

SUB = starter("subscriptions")  # a shipped starter rule, taken from the data
SUB_SEARCH = f"/categories?q={SUB.keyword.lower()}&source=starter"
HTMX = {"HX-Request": "true"}
OTHER_REASON = "Other is used for transactions that don't match a rule"
SHOP_ROWS: list[Row] = [
    ("2026-11-03", "EXAMPLE SHOP", "10.00"),
    ("2026-11-04", "EXAMPLE SHOP", "11.00"),
    ("2026-11-05", "EXAMPLE SHOP", "12.00"),
]

POSTS = [
    "/categories",
    "/categories/reorder",
    "/categories/1/move",
    "/categories/1/edit",
    "/categories/1/delete",
    "/categories/rules/1/edit",
    "/categories/rules/1/delete",
    f"/categories/rules/starter/{SUB.key}/enabled",
]
GETS = [
    "/categories/1/edit",
    "/categories/1/delete",
    "/categories/rules/1/edit",
    "/categories/rules/1/delete",
]


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


@pytest.fixture
def shop(started: Site, builders: Builders) -> Site:
    """Three transactions of one merchant, taught as Shopping (one learned rule)."""
    builders.import_rows(SHOP_ROWS, teach={"EXAMPLE SHOP": "Shopping"})
    return started


def _page(site: Site, path: str = "/categories") -> str:
    return str(site.client.get(path, follow_redirects=False).text)


def _ids(site: Site) -> dict[str, str]:
    return {
        row.child_text("category-name"): row.attrs["data-category-id"]
        for row in elements_with_testid(_page(site), "category-row")
    }


def _names(site: Site) -> list[str]:
    return site.categories()


def _post(
    site: Site,
    path: str,
    data: dict[str, str] | list[tuple[str, str]] | None = None,
    *,
    headers: dict[str, str] | None = None,
) -> Response:
    token = form_value(_page(site), "csrf_token")
    pairs = [("csrf_token", token), *(data.items() if isinstance(data, dict) else data or [])]
    fields: dict[str, list[str]] = {}
    for name, value in pairs:  # a repeated name (the reorder list) becomes a list of values
        fields.setdefault(name, []).append(value)
    response: Response = site.client.post(
        path, data=fields, headers=headers, follow_redirects=False
    )
    return response


def _rule_id(site: Site) -> str:
    rows = elements_with_testid(_page(site, "/categories?source=yours"), "rule-row")
    return rows[0].attrs["data-rule-id"]


def _categories_of(site: Site) -> list[str]:
    return [row.category for row in site.transactions()]


# -- the gates -----------------------------------------------------------------------------------


@pytest.mark.parametrize("path", GETS)
def test_a_logged_out_visitor_is_sent_to_login_from_every_get(site: Site, path: str) -> None:
    site.create_account()
    response = site.get(path)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", POSTS)
def test_a_logged_out_post_is_sent_to_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")
    response = site.client.post(path, data={"csrf_token": token}, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", POSTS)
def test_every_post_needs_a_csrf_token(started: Site, path: str) -> None:
    response = started.client.post(path, data={"name": "x"}, follow_redirects=False)
    assert response.status_code == 403


@pytest.mark.parametrize(
    "path",
    ["/categories/abc/edit", "/categories/abc/delete", "/categories/rules/abc/edit"],
)
def test_a_non_numeric_id_is_not_found_not_unprocessable(started: Site, path: str) -> None:
    assert started.client.get(path, follow_redirects=False).status_code == 404


# -- add -----------------------------------------------------------------------------------------


def test_adding_a_category_redirects_and_lists_it_before_other_with_its_colour(
    started: Site,
) -> None:
    response = _post(started, "/categories", {"name": "  Pets "})
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    assert _names(started)[-2:] == ["Pets", "Other"]
    assert started.category_colours()["Pets"] == "cat-1"  # all 13 used once: lowest index


def test_an_explicit_colour_is_used(started: Site) -> None:
    _post(started, "/categories", {"name": "Pets", "colour_index": "9"})
    assert started.category_colours()["Pets"] == "cat-9"


def test_the_form_offers_thirteen_swatches_with_the_pre_chosen_one_checked(started: Site) -> None:
    html = _page(started)
    assert html.count('name="colour_index"') == 13
    assert len(re.findall(r'name="colour_index"[^>]*\schecked', html)) == 1
    assert 'aria-label="Colour 13"' in html


def test_a_duplicate_name_shows_the_message_with_a_400_and_changes_nothing(started: Site) -> None:
    response = _post(started, "/categories", {"name": "groceries"})
    assert response.status_code == 400
    assert 'A category called "Groceries" already exists' in visible_text(response.text)
    assert "<html" in response.text  # the whole page, with the field still filled
    assert 'value="groceries"' in response.text
    assert len(_names(started)) == 13


@pytest.mark.parametrize("name", ["", "   ", "x" * 41])
def test_a_name_outside_one_to_forty_characters_is_refused(started: Site, name: str) -> None:
    response = _post(started, "/categories", {"name": name})
    assert response.status_code == 400
    assert "Category name must be 1 to 40 characters" in visible_text(response.text)
    assert len(_names(started)) == 13


def test_a_colour_outside_the_palette_is_refused(started: Site) -> None:
    response = _post(started, "/categories", {"name": "Pets", "colour_index": "99"})
    assert response.status_code == 400
    assert "Choose a colour" in visible_text(response.text)
    assert "Pets" not in _names(started)


def test_a_new_category_is_in_the_filter_and_the_picker(started: Site, builders: Builders) -> None:
    builders.import_rows([("2026-11-03", "EXAMPLE PET SUPPLIES", "32.00")])
    _post(started, "/categories", {"name": "Pets"})
    assert "Pets" in started.category_options()
    filter_labels = [
        label for _, label, _ in select_options(_page(started, "/transactions"), "category")
    ]
    assert "Pets" in filter_labels


# -- rename --------------------------------------------------------------------------------------


def test_the_edit_page_is_a_page_and_with_htmx_a_drawer(started: Site) -> None:
    category = _ids(started)["Shopping"]
    page = started.client.get(f"/categories/{category}/edit?next=/categories")
    drawer = started.client.get(f"/categories/{category}/edit?next=/categories", headers=HTMX)
    assert page.status_code == drawer.status_code == 200
    assert "<html" in page.text
    assert "<html" not in drawer.text
    assert 'role="dialog"' in drawer.text
    assert 'value="Shopping"' in drawer.text
    assert drawer.text.count('name="colour_index"') == 13


def test_renaming_redirects_and_htmx_gets_a_client_redirect(started: Site) -> None:
    category = _ids(started)["Shopping"]
    plain = _post(started, f"/categories/{category}/edit", {"name": "Retail", "colour_index": "3"})
    assert (plain.status_code, plain.headers["location"]) == (303, "/categories")
    assert started.category_colours()["Retail"] == "cat-3"

    drawer = _post(
        started,
        f"/categories/{category}/edit",
        {"name": "Retail goods", "colour_index": "3", "next": "/categories?page=2"},
        headers=HTMX,
    )
    assert (drawer.status_code, drawer.headers["hx-redirect"]) == (200, "/categories?page=2")
    assert "Retail goods" in _names(started)


def test_a_clashing_rename_is_a_400_with_the_message_in_the_form(started: Site) -> None:
    category = _ids(started)["Shopping"]
    response = _post(
        started,
        f"/categories/{category}/edit",
        {"name": "GROCERIES", "colour_index": "7"},
        headers=HTMX,
    )
    assert response.status_code == 400
    assert 'A category called "Groceries" already exists' in visible_text(response.text)
    assert "<html" not in response.text
    assert "Shopping" in _names(started)


def test_other_is_refused_by_the_server_too(started: Site) -> None:
    other = _ids(started)["Other"]
    for response in (
        started.client.get(f"/categories/{other}/edit", follow_redirects=False),
        _post(started, f"/categories/{other}/edit", {"name": "Misc", "colour_index": "1"}),
        started.client.get(f"/categories/{other}/delete", follow_redirects=False),
        _post(started, f"/categories/{other}/delete", {"move_to": _ids(started)["Shopping"]}),
        _post(started, f"/categories/{other}/move", {"direction": "up"}),
    ):
        assert response.status_code == 400
        assert 'role="alert"' in response.text
        assert OTHER_REASON in visible_text(response.text)
    assert _names(started)[-1] == "Other"


def test_an_unknown_category_is_not_found(started: Site) -> None:
    assert started.client.get("/categories/9999/edit").status_code == 404
    assert started.client.get("/categories/9999/delete").status_code == 404
    assert _post(started, "/categories/9999/edit", {"name": "X"}).status_code == 404
    assert _post(started, "/categories/9999/delete", {"move_to": "1"}).status_code == 404
    assert _post(started, "/categories/9999/move", {"direction": "up"}).status_code == 404


# -- delete --------------------------------------------------------------------------------------


def test_the_delete_question_counts_what_moves_and_preselects_other(shop: Site) -> None:
    category = _ids(shop)["Shopping"]
    page = shop.client.get(f"/categories/{category}/delete")
    text = visible_text(page.text)
    # 3 transactions, 1 learned rule plus the starter rules that resolve to Shopping.
    assert "Move 3 transactions and " in text
    assert ' from "Shopping" to:' in text
    options = select_options(page.text, "move_to")
    labels = [label for _, label, _ in options]
    assert "Shopping" not in labels
    assert len(labels) == 12
    assert [label for _, label, selected in options if selected] == ["Other"]


def test_the_delete_question_is_singular_for_one(started: Site, builders: Builders) -> None:
    builders.import_rows(
        [("2026-11-03", "EXAMPLE CAFE", "5.00")], teach={"EXAMPLE CAFE": "Gifts & Charity"}
    )
    page = started.client.get(f"/categories/{_ids(started)['Gifts & Charity']}/delete")
    assert "Move 1 transaction and " in visible_text(page.text)


def test_with_htmx_the_delete_question_is_a_dialog(shop: Site) -> None:
    category = _ids(shop)["Shopping"]
    dialog = shop.client.get(f"/categories/{category}/delete", headers=HTMX)
    assert dialog.status_code == 200
    assert "<html" not in dialog.text
    assert "<dialog" in dialog.text
    assert "data-modal" in dialog.text
    assert 'Delete "Shopping"?' in visible_text(dialog.text)


def test_confirming_moves_everything_and_removes_the_category(shop: Site) -> None:
    ids = _ids(shop)
    response = _post(
        shop, f"/categories/{ids['Shopping']}/delete", {"move_to": ids["Gifts & Charity"]}
    )
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    assert "Shopping" not in _names(shop)
    assert set(_categories_of(shop)) == {"Gifts & Charity"}
    assert [r.category for r in shop.rules() if r.source == "Yours"] == ["Gifts & Charity"]


def test_deleting_to_a_category_that_has_vanished_is_refused_and_moves_nothing(shop: Site) -> None:
    ids = _ids(shop)
    _post(shop, f"/categories/{ids['Gifts & Charity']}/delete", {"move_to": ids["Other"]})
    response = _post(
        shop, f"/categories/{ids['Shopping']}/delete", {"move_to": ids["Gifts & Charity"]}
    )
    assert response.status_code == 400
    assert "Choose a category" in visible_text(response.text)
    assert "Shopping" in _names(shop)
    assert set(_categories_of(shop)) == {"Shopping"}


@pytest.mark.parametrize("target", ["same", "", "abc", "0"])
def test_a_bad_or_self_target_is_refused(shop: Site, target: str) -> None:
    category = _ids(shop)["Shopping"]
    response = _post(
        shop,
        f"/categories/{category}/delete",
        {"move_to": category if target == "same" else target},
    )
    assert response.status_code == 400
    assert "Choose a category" in visible_text(response.text)
    assert set(_categories_of(shop)) == {"Shopping"}
    assert "Shopping" in _names(shop)


# -- order ---------------------------------------------------------------------------------------


def test_reorder_persists_and_keeps_other_last(started: Site) -> None:
    ids = _ids(started)
    order = [ids["Shopping"], ids["Groceries"], ids["Other"]]
    response = _post(started, "/categories/reorder", [("category_id", value) for value in order])
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    names = _names(started)
    assert names[:2] == ["Shopping", "Groceries"]
    assert names[-1] == "Other"
    assert len(names) == 13


def test_a_hostile_next_falls_back_to_the_page(started: Site) -> None:
    for hostile in (
        "https://example.invalid/",
        "//example.invalid",
        "/dashboard",
        "/categories\\x",
    ):
        response = _post(started, "/categories/reorder", {"next": hostile})
        assert response.headers["location"] == "/categories"
    kept = _post(started, "/categories/reorder", {"next": "/categories?page=2"})
    assert kept.headers["location"] == "/categories?page=2"


def test_move_up_and_down_buttons_reorder_by_one(started: Site) -> None:
    shopping = _ids(started)["Shopping"]
    _post(started, f"/categories/{shopping}/move", {"direction": "up"})
    assert _names(started)[5:7] == ["Shopping", "Home & Maintenance"]
    _post(started, f"/categories/{shopping}/move", {"direction": "down"})
    assert _names(started)[5:7] == ["Home & Maintenance", "Shopping"]


def test_other_has_disabled_controls_and_a_reason_and_no_drag(started: Site) -> None:
    html = _page(started)
    rows = elements_with_testid(html, "category-row")
    other = rows[-1]
    assert "draggable" not in other.attrs
    assert all(row.attrs.get("draggable") == "true" for row in rows[:-1])
    assert other.child_text("category-reason") == OTHER_REASON
    controls = started.category_controls("Other")
    assert (controls.can_rename, controls.can_delete) == (False, False)
    groceries = started.category_controls("Groceries")
    assert (groceries.can_rename, groceries.can_delete, groceries.reason) == (True, True, "")
    assert 'aria-label="Drag to reorder Groceries"' in html
    assert 'aria-label="Edit Groceries"' in html
    assert 'aria-label="Delete Groceries"' in html
    assert 'aria-label="Move up Shopping"' in html
    assert 'aria-label="Move down Shopping"' in html


# -- editing a learned rule ----------------------------------------------------------------------


def _rule_form(site: Site, rule_id: str) -> dict[str, str]:
    html = _page(site, f"/categories/rules/{rule_id}/edit")
    return {
        "keyword": form_value(html, "keyword"),
        "category_id": next(
            value for value, _, selected in select_options(html, "category_id") if selected
        ),
    }


def test_the_rule_edit_page_is_a_page_and_with_htmx_a_drawer(shop: Site) -> None:
    rule_id = _rule_id(shop)
    page = shop.client.get(f"/categories/rules/{rule_id}/edit")
    drawer = shop.client.get(f"/categories/rules/{rule_id}/edit", headers=HTMX)
    assert page.status_code == drawer.status_code == 200
    assert "<html" in page.text
    assert "<html" not in drawer.text
    assert 'value="EXAMPLE SHOP"' in drawer.text
    assert [
        label for _, label, selected in select_options(page.text, "category_id") if selected
    ] == ["Shopping"]


def test_the_first_submit_asks_and_changes_nothing(shop: Site) -> None:
    rule_id = _rule_id(shop)
    gifts = _ids(shop)["Gifts & Charity"]
    before = _categories_of(shop)
    response = _post(
        shop,
        f"/categories/rules/{rule_id}/edit",
        {"keyword": "EXAMPLE SHOP", "category_id": gifts},
        headers=HTMX,
    )
    assert response.status_code == 200
    # Two of the three move: the one categorised by hand is never changed.
    text = visible_text(response.text)
    assert "Also re-categorise the 2 past transactions it matches?" in text
    assert "No, only future imports" in text
    assert form_value(response.text, "confirmed") == "1"
    assert _categories_of(shop) == before
    assert [r.category for r in shop.rules() if r.source == "Yours"] == ["Shopping"]


def test_yes_saves_the_rule_and_moves_exactly_the_counted_transactions(shop: Site) -> None:
    rule_id = _rule_id(shop)
    gifts = _ids(shop)["Gifts & Charity"]
    response = _post(
        shop,
        f"/categories/rules/{rule_id}/edit",
        {
            "keyword": "EXAMPLE SHOP",
            "category_id": gifts,
            "confirmed": "1",
            "recategorise": "yes",
            "next": "/categories",
        },
    )
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    assert sorted(_categories_of(shop)) == ["Gifts & Charity", "Gifts & Charity", "Shopping"]
    assert [r.category for r in shop.rules() if r.source == "Yours"] == ["Gifts & Charity"]


def test_no_saves_the_rule_and_moves_no_transaction(shop: Site) -> None:
    rule_id = _rule_id(shop)
    gifts = _ids(shop)["Gifts & Charity"]
    before = _categories_of(shop)
    response = _post(
        shop,
        f"/categories/rules/{rule_id}/edit",
        {"keyword": "EXAMPLE SHOP", "category_id": gifts, "confirmed": "1", "recategorise": "no"},
        headers=HTMX,
    )
    assert (response.status_code, response.headers["hx-redirect"]) == (200, "/categories")
    assert _categories_of(shop) == before
    assert [r.category for r in shop.rules() if r.source == "Yours"] == ["Gifts & Charity"]


def test_an_edit_that_changes_nothing_redirects_without_asking(shop: Site) -> None:
    rule_id = _rule_id(shop)
    response = _post(shop, f"/categories/rules/{rule_id}/edit", _rule_form(shop, rule_id))
    assert (response.status_code, response.headers["location"]) == (303, "/categories")


def test_a_changed_keyword_is_normalised_and_counted(shop: Site) -> None:
    rule_id = _rule_id(shop)
    form = _rule_form(shop, rule_id)
    response = _post(
        shop, f"/categories/rules/{rule_id}/edit", {**form, "keyword": "  example  shop  1"}
    )
    assert response.status_code == 200
    assert "Also re-categorise the 0 past transactions it matches?" in visible_text(response.text)
    assert form_value(response.text, "keyword") == "EXAMPLE SHOP 1"


def test_the_question_is_singular_for_one_transaction(started: Site, builders: Builders) -> None:
    builders.import_rows(SHOP_ROWS[:2], teach={"EXAMPLE SHOP": "Shopping"})
    rule_id = _rule_id(started)
    gifts = _ids(started)["Gifts & Charity"]
    response = _post(
        started,
        f"/categories/rules/{rule_id}/edit",
        {"keyword": "EXAMPLE SHOP", "category_id": gifts},
    )
    assert "Also re-categorise the 1 past transaction it matches?" in visible_text(response.text)


def test_an_empty_keyword_is_refused_with_a_400(shop: Site) -> None:
    rule_id = _rule_id(shop)
    form = _rule_form(shop, rule_id)
    empty = _post(shop, f"/categories/rules/{rule_id}/edit", {**form, "keyword": "  "})
    assert empty.status_code == 400
    assert "Enter a merchant name or keyword" in visible_text(empty.text)


def test_a_duplicate_keyword_is_refused(started: Site, builders: Builders) -> None:
    builders.import_rows(
        [("2026-11-03", "EXAMPLE SHOP", "5.00"), ("2026-11-04", "EXAMPLE CAFE", "5.00")],
        teach={"EXAMPLE SHOP": "Shopping", "EXAMPLE CAFE": "Gifts & Charity"},
    )
    rows = elements_with_testid(_page(started, "/categories?source=yours"), "rule-row")
    by_keyword = {r.child_text("rule-keyword"): r.attrs["data-rule-id"] for r in rows}
    # Turn the café rule into the keyword rule SHOP (saved, "No, only future imports").
    cafe_form = _rule_form(started, by_keyword["EXAMPLE CAFE"])
    saved = _post(
        started,
        f"/categories/rules/{by_keyword['EXAMPLE CAFE']}/edit",
        {**cafe_form, "keyword": "shop", "confirmed": "1", "recategorise": "no"},
    )
    assert saved.status_code == 303
    # Another rule may not take the same keyword.
    shop_form = _rule_form(started, by_keyword["EXAMPLE SHOP"])
    response = _post(
        started,
        f"/categories/rules/{by_keyword['EXAMPLE SHOP']}/edit",
        {**shop_form, "keyword": " Shop "},
    )
    assert response.status_code == 400
    assert 'A rule for "SHOP" already exists' in visible_text(response.text)


def test_an_unknown_rule_is_not_found(started: Site) -> None:
    assert started.client.get("/categories/rules/9999/edit").status_code == 404
    assert started.client.get("/categories/rules/9999/delete").status_code == 404
    assert _post(started, "/categories/rules/9999/edit", {"keyword": "X"}).status_code == 404
    assert _post(started, "/categories/rules/9999/delete").status_code == 404


# -- deleting a learned rule and the starter switch ---------------------------------------------


def test_deleting_a_rule_asks_first_and_keeps_the_categories_it_gave(shop: Site) -> None:
    rule_id = _rule_id(shop)
    dialog = shop.client.get(f"/categories/rules/{rule_id}/delete", headers=HTMX)
    assert "<dialog" in dialog.text
    assert (
        'Delete the rule for "EXAMPLE SHOP"? Transactions already categorised keep their category.'
        in visible_text(dialog.text)
    )
    page = shop.client.get(f"/categories/rules/{rule_id}/delete")
    assert "<html" in page.text

    response = _post(shop, f"/categories/rules/{rule_id}/delete", {"next": "/categories"})
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
    assert not [r for r in shop.rules() if r.source == "Yours"]
    assert set(_categories_of(shop)) == {"Shopping"}


def test_turning_a_starter_rule_off_and_on(started: Site, builders: Builders) -> None:
    def starter_row() -> tuple[bool, str]:
        rows = elements_with_testid(_page(started, SUB_SEARCH), "rule-row")
        return "Off" in rows[0].text, rows[0].child_text("rule-toggle")

    assert starter_row() == (False, "Turn off")
    response = _post(
        started,
        f"/categories/rules/starter/{SUB.key}/enabled",
        {"enabled": "false", "next": SUB_SEARCH},
    )
    assert (response.status_code, response.headers["location"]) == (303, SUB_SEARCH)
    assert starter_row() == (True, "Turn on")
    builders.import_rows([("2026-11-03", f"{SUB.keyword}.COM", "16.99")])
    assert [r.category for r in started.transactions()] == ["Other"]

    _post(started, f"/categories/rules/starter/{SUB.key}/enabled", {"enabled": "true"})
    assert starter_row() == (False, "Turn off")


def test_an_unknown_starter_key_is_not_found(started: Site) -> None:
    response = _post(started, "/categories/rules/starter/nope/enabled", {"enabled": "false"})
    assert response.status_code == 404


@pytest.mark.parametrize("data", [{}, {"enabled": ""}, {"enabled": "maybe"}, {"enabled": "True"}])
def test_the_starter_switch_accepts_only_true_or_false(started: Site, data: dict[str, str]) -> None:
    response = _post(started, f"/categories/rules/starter/{SUB.key}/enabled", data)
    assert response.status_code == 400
    rows = elements_with_testid(_page(started, SUB_SEARCH), "rule-row")
    assert "Off" not in rows[0].text


# -- the edges of these forms --------------------------------------------------------------------


@pytest.mark.parametrize("colour", ["abc", "1.5", " x"])
def test_a_non_numeric_colour_is_refused_with_the_message_and_changes_nothing(
    started: Site, colour: str
) -> None:
    category = _ids(started)["Shopping"]
    colours = started.category_colours()
    for headers in ({}, HTMX):
        response = _post(
            started,
            f"/categories/{category}/edit",
            {"name": "Retail", "colour_index": colour},
            headers=headers,
        )
        assert response.status_code == 400
        assert "Choose a colour" in visible_text(response.text)
        assert 'value="Retail"' in response.text  # the form is shown again with what was typed
    assert started.category_colours() == colours
    assert "Shopping" in _names(started)


@pytest.mark.parametrize("colour", ["", None])
def test_an_empty_or_absent_colour_keeps_the_current_one(started: Site, colour: str | None) -> None:
    category = _ids(started)["Shopping"]
    before = started.category_colours()["Shopping"]
    data = {"name": "Retail"} if colour is None else {"name": "Retail", "colour_index": colour}
    response = _post(started, f"/categories/{category}/edit", data)
    assert response.status_code == 303
    assert started.category_colours()["Retail"] == before


def test_other_over_htmx_is_a_small_error_not_the_whole_page(started: Site) -> None:
    other = _ids(started)["Other"]
    shopping = _ids(started)["Shopping"]
    responses = [
        started.client.get(f"/categories/{other}/edit", headers=HTMX),
        started.client.get(f"/categories/{other}/delete", headers=HTMX),
        _post(
            started,
            f"/categories/{other}/edit",
            {"name": "Misc", "colour_index": "1"},
            headers=HTMX,
        ),
        _post(started, f"/categories/{other}/delete", {"move_to": shopping}, headers=HTMX),
        _post(started, f"/categories/{other}/move", {"direction": "up"}, headers=HTMX),
    ]
    for response in responses:
        assert response.status_code == 400
        assert OTHER_REASON in visible_text(response.text)
        assert 'role="alert"' in response.text
        assert "<html" not in response.text
        assert "Categories & Rules" not in visible_text(response.text)
    plain = _post(started, f"/categories/{other}/edit", {"name": "Misc", "colour_index": "1"})
    assert plain.status_code == 400
    assert "<html" in plain.text
    assert OTHER_REASON in visible_text(plain.text)
    assert "Categories & Rules" in visible_text(plain.text)


def test_the_rule_form_keyword_is_limited_and_the_drawer_form_disables_its_buttons(
    shop: Site,
) -> None:
    rule_id = _rule_id(shop)
    drawer = shop.client.get(f"/categories/rules/{rule_id}/edit", headers=HTMX)
    page = shop.client.get(f"/categories/rules/{rule_id}/edit")
    assert 'maxlength="255"' in drawer.text
    assert 'maxlength="255"' in page.text
    assert 'hx-disabled-elt="find button[type=submit]"' in drawer.text
    assert "hx-disabled-elt" not in page.text


def test_a_too_long_keyword_is_refused_with_the_message_and_changes_nothing(shop: Site) -> None:
    rule_id = _rule_id(shop)
    form = _rule_form(shop, rule_id)
    before = _categories_of(shop)
    for confirmed in ({}, {"confirmed": "1", "recategorise": "yes"}):
        response = _post(
            shop, f"/categories/rules/{rule_id}/edit", {**form, "keyword": "K" * 256, **confirmed}
        )
        assert response.status_code == 400
        assert "Keyword must be 255 characters or fewer" in visible_text(response.text)
    assert _categories_of(shop) == before
    assert [r.keyword for r in shop.rules() if r.source == "Yours"] == ["EXAMPLE SHOP"]


def test_a_rejected_rule_edit_keeps_the_submitted_category_selected(shop: Site) -> None:
    rule_id = _rule_id(shop)
    gifts = _ids(shop)["Gifts & Charity"]
    empty_keyword = _post(
        shop, f"/categories/rules/{rule_id}/edit", {"keyword": " ", "category_id": gifts}
    )
    assert empty_keyword.status_code == 400
    assert [
        label
        for _, label, selected in select_options(empty_keyword.text, "category_id")
        if selected
    ] == ["Gifts & Charity"]

    gone = _post(
        shop,
        f"/categories/rules/{rule_id}/edit",
        {"keyword": "EXAMPLE SHOP", "category_id": "9999"},
    )
    assert gone.status_code == 400
    assert "Choose a category" in visible_text(gone.text)
    assert [
        (value, label)
        for value, label, selected in select_options(gone.text, "category_id")
        if selected
    ] == [("", "Choose a category")]


@pytest.mark.parametrize("sent", ["//evil.example/x", "/categoriesfoo", "/categories/../x"])
def test_a_hostile_next_is_not_followed_after_a_rule_edit(shop: Site, sent: str) -> None:
    rule_id = _rule_id(shop)
    form = _rule_form(shop, rule_id)
    response = _post(shop, f"/categories/rules/{rule_id}/edit", {**form, "next": sent})
    assert (response.status_code, response.headers["location"]) == (303, "/categories")
