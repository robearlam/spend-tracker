"""The edit drawer and the Categories & Rules page in a real browser: HTMX, focus and layout."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from tests.fakes.clock import FakeClock
from tests.support.browser import log_in_existing
from tests.support.builders import Builders
from tests.support.site import Site
from tests.support.starter import starter

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
PHONE_HEIGHT = 900
MIN_TOUCH_TARGET = 44
OFFER_TEXT = "Always categorise descriptions containing this keyword as"


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(
        [
            ("2026-11-28", "EXAMPLE BAKERY HILLTON", "6.20"),
            ("2026-11-27", "EXAMPLE BAKERY HILLTON", "4.50"),
            ("2026-11-26", "EXAMPLE FRESHWAY 3021", "76.40"),
        ]
    )


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_the_drawer_offers_the_rule_only_after_the_category_changes_and_save_moves_the_rest(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/transactions")

    bakery_rows = page.get_by_role("row").filter(has_text="EXAMPLE BAKERY HILLTON")
    bakery_rows.first.get_by_role("link", name="Edit transaction").click()
    dialog = page.get_by_role("dialog", name="Edit transaction")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_text(OFFER_TEXT)).to_be_hidden()
    expect(dialog.get_by_text("Was: Other")).to_be_hidden()

    dialog.get_by_label("Category").select_option(label="Eating Out & Takeaway")
    expect(dialog.get_by_text("Was: Other")).to_be_visible()
    expect(dialog.get_by_text(OFFER_TEXT)).to_be_visible()
    expect(dialog.get_by_label("Keyword to match")).to_have_value("EXAMPLE BAKERY HILLTON")
    expect(dialog.get_by_text("Untick for Just this once", exact=False)).to_be_visible()

    dialog.get_by_label("Category").select_option(label="Other")
    expect(dialog.get_by_text(OFFER_TEXT)).to_be_hidden()
    dialog.get_by_label("Category").select_option(label="Eating Out & Takeaway")

    dialog.get_by_role("button", name="Save").click()

    expect(page.get_by_role("row").filter(has_text="Eating Out & Takeaway")).to_have_count(2)
    expect(page.get_by_role("dialog")).to_have_count(0)
    assert problems == []


def test_escape_closes_the_drawer_and_focus_returns_to_the_edit_link(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/transactions")
    row = page.get_by_role("row").filter(has_text="EXAMPLE FRESHWAY 3021")
    link = row.get_by_role("link", name="Edit transaction")
    link.click()
    expect(page.get_by_role("dialog")).to_be_visible()
    expect(page.get_by_label("Category").last).to_be_focused()

    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(link).to_be_focused()


def test_the_close_button_and_cancel_close_the_drawer(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/transactions")
    link = (
        page.get_by_role("row")
        .filter(has_text="EXAMPLE FRESHWAY 3021")
        .get_by_role("link", name="Edit transaction")
    )
    link.click()
    page.get_by_role("dialog").get_by_role("link", name="Close").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(link).to_be_focused()

    link.click()
    page.get_by_role("dialog").get_by_role("link", name="Cancel").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    assert page.url.endswith("/transactions")  # no navigation happened


def test_on_a_phone_the_row_opens_a_full_screen_sheet(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": PHONE_HEIGHT})
    page.emulate_media(reduced_motion="reduce")  # no slide-in, so the boxes below are final
    log_in_existing(page)
    page.goto("/transactions")

    page.locator("tr", has_text="EXAMPLE FRESHWAY 3021").click()

    dialog = page.get_by_role("dialog", name="Edit transaction")
    expect(dialog).to_be_visible()
    close = dialog.get_by_role("link", name="Close").bounding_box()
    save = dialog.get_by_role("button", name="Save").bounding_box()
    select = dialog.get_by_label("Category").bounding_box()
    assert close is not None
    assert save is not None
    assert select is not None
    assert close["width"] >= MIN_TOUCH_TARGET
    assert close["height"] >= MIN_TOUCH_TARGET
    assert save["y"] + save["height"] <= PHONE_HEIGHT
    assert save["height"] >= MIN_TOUCH_TARGET
    assert select["width"] > PHONE_WIDTH * 0.8  # the sheet fills the screen
    assert select["x"] < 40


def test_the_categories_page_fits_a_phone_and_search_filters_the_rules(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": PHONE_HEIGHT})
    log_in_existing(page)
    page.goto("/categories")

    expect(page.get_by_role("heading", name="Categories & Rules")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    page.get_by_label("Source").select_option("starter")
    page.wait_for_url("**/categories?*source=starter*")
    keyword = starter("subscriptions").keyword  # a shipped starter rule, taken from the data
    page.get_by_label("Search keywords").fill(keyword.lower())
    page.keyboard.press("Enter")
    page.wait_for_url(f"**/categories?*q={keyword.lower()}*")
    expect(page.get_by_text(keyword, exact=True)).to_be_visible()
    assert problems == []
