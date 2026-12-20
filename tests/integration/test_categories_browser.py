"""Managing categories and rules in a real browser: drag and drop, dialogs, drawers and a phone."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from tests.fakes.clock import FakeClock
from tests.support.browser import log_in_existing
from tests.support.builders import Builders
from tests.support.site import Site

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
PHONE_HEIGHT = 900
MIN_TOUCH_TARGET = 44
SHOP_ROWS = [
    ("2026-11-03", "EXAMPLE SHOP", "10.00"),
    ("2026-11-04", "EXAMPLE SHOP", "11.00"),
    ("2026-11-05", "EXAMPLE SHOP", "12.00"),
]


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    """Three transactions of one merchant, taught as Shopping: one learned rule, two that follow."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(SHOP_ROWS, teach={"EXAMPLE SHOP": "Shopping"})


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def _names(page: Page) -> list[str]:
    return page.get_by_test_id("category-name").all_inner_texts()


def test_dragging_a_row_reorders_the_categories_and_the_order_persists(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    assert _names(page)[:3] == ["Groceries", "Eating Out & Takeaway", "Bills & Utilities"]

    shopping = page.get_by_test_id("category-row").filter(has_text="Shopping")
    groceries = page.get_by_test_id("category-row").filter(has_text="Groceries")
    with page.expect_navigation():
        shopping.drag_to(groceries)

    page.reload()
    names = _names(page)
    assert names[:2] == ["Shopping", "Groceries"]
    assert names[-1] == "Other"
    assert len(names) == 13
    assert problems == []


def test_other_is_not_draggable_and_nothing_can_be_dropped_below_it(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/categories")
    other = page.get_by_test_id("category-row").filter(has_text="Other is used")
    expect(other).not_to_have_attribute("draggable", "true")

    gifts = page.get_by_test_id("category-row").filter(has_text="Gifts & Charity")
    with page.expect_navigation():
        gifts.drag_to(other)

    page.reload()
    names = _names(page)
    assert names[-2:] == ["Gifts & Charity", "Other"]


def test_the_delete_dialog_opens_with_the_question_and_escape_gives_focus_back(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    trigger = page.get_by_role("link", name="Delete Shopping")
    trigger.click()

    dialog = page.get_by_role("dialog", name='Delete "Shopping"?')
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("Move 3 transactions and ")
    expect(dialog).to_contain_text('from "Shopping" to:')
    expect(dialog.get_by_role("combobox").locator("option:checked")).to_have_text("Other")
    expect(dialog.get_by_role("combobox").locator("option", has_text="Shopping")).to_have_count(0)

    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.locator("#dialog")).to_be_empty()
    expect(trigger).to_be_focused()
    assert problems == []


def test_cancel_closes_the_dialog_and_confirming_moves_everything(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    trigger = page.get_by_role("link", name="Delete Shopping")

    trigger.click()
    page.get_by_role("dialog").get_by_role("link", name="Cancel").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.locator("#dialog")).to_be_empty()
    expect(trigger).to_be_focused()
    assert page.url.endswith("/categories")  # nothing was submitted

    trigger.click()
    dialog = page.get_by_role("dialog", name='Delete "Shopping"?')
    dialog.get_by_role("combobox").select_option(label="Gifts & Charity")
    dialog.get_by_role("button", name="Delete").click()

    expect(page.get_by_test_id("category-name").filter(has_text="Shopping")).to_have_count(0)
    page.goto("/transactions?month=all")
    expect(page.get_by_role("row").filter(has_text="Gifts & Charity")).to_have_count(3)
    assert problems == []


def test_the_rule_drawer_asks_before_saving_and_escape_closes_it(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    trigger = page.get_by_role("link", name="Edit rule EXAMPLE SHOP")
    trigger.click()

    drawer = page.get_by_role("dialog", name="Edit rule")
    expect(drawer).to_be_visible()
    drawer.get_by_label("Category").select_option(label="Gifts & Charity")
    drawer.get_by_role("button", name="Save").click()
    expect(drawer).to_contain_text("Also re-categorise the 2 past transactions it matches?")
    expect(drawer.get_by_role("button", name="Yes")).to_be_visible()
    expect(drawer.get_by_role("button", name="No, only future imports")).to_be_visible()

    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(trigger).to_be_focused()
    page.reload()
    row = page.get_by_test_id("rule-row").filter(has_text="EXAMPLE SHOP")
    expect(row.get_by_test_id("rule-category")).to_have_text("Shopping")  # nothing was saved
    assert problems == []


def test_answering_yes_saves_the_rule_and_moves_the_past_transactions(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    page.get_by_role("link", name="Edit rule EXAMPLE SHOP").click()
    drawer = page.get_by_role("dialog", name="Edit rule")
    drawer.get_by_label("Category").select_option(label="Gifts & Charity")
    drawer.get_by_role("button", name="Save").click()
    drawer.get_by_role("button", name="Yes", exact=True).click()

    row = page.get_by_test_id("rule-row").filter(has_text="EXAMPLE SHOP")
    expect(row.get_by_test_id("rule-category")).to_have_text("Gifts & Charity")
    page.goto("/transactions?month=all")
    expect(page.get_by_role("row").filter(has_text="Gifts & Charity")).to_have_count(2)
    expect(page.get_by_role("row").filter(has_text="Shopping")).to_have_count(1)
    assert problems == []


def test_a_new_category_can_be_added_from_the_page(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")

    page.get_by_label("New category name").fill("groceries")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_text('A category called "Groceries" already exists')).to_be_visible()

    page.get_by_label("New category name").fill("Pets")
    page.get_by_label("Colour 9").check(force=True)
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_test_id("category-row").nth(-2)).to_contain_text("Pets")
    assert page.get_by_test_id("category-row").nth(-2).get_attribute("data-colour") == "cat-9"
    # The refused first attempt is a 400 the browser logs; there is nothing else (no CSP errors).
    assert [text for text in problems if "status of 400" not in text] == []


def test_on_a_phone_the_page_fits_and_the_controls_are_touch_sized(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": PHONE_HEIGHT})
    log_in_existing(page)
    page.goto("/categories")

    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    expect(
        page.get_by_text("Other is used for transactions that don't match a rule")
    ).to_be_visible()
    controls = [
        page.get_by_role("link", name="Edit Groceries"),
        page.get_by_role("link", name="Delete Groceries"),
        page.get_by_role("button", name="Move down Groceries"),
        page.get_by_role("link", name="Edit rule EXAMPLE SHOP"),
        page.get_by_role("link", name="Delete rule EXAMPLE SHOP"),
    ]
    for control in controls:
        box = control.bounding_box()
        assert box is not None
        assert box["width"] >= MIN_TOUCH_TARGET
        assert box["height"] >= MIN_TOUCH_TARGET
    assert problems == []
