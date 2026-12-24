"""The transactions page in a real browser: phone layout, filter chips, autosubmit and CSP."""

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
MIN_TOUCH_TARGET = 44


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(
        [
            ("2026-11-28", "EXAMPLE FRESHWAY 3021", "76.40"),
            ("2026-11-27", "EXAMPLE NOODLE HOUSE", "38.50"),
            ("2026-11-26", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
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


def test_the_phone_groups_rows_under_day_headings_with_tall_filter_chips(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/transactions")

    expect(page.get_by_text("Saturday 28 November")).to_be_visible()
    expect(page.get_by_text("Friday 27 November")).to_be_visible()
    expect(page.get_by_role("columnheader", name="Description")).to_be_hidden()
    for name in ("Category", "Type"):
        box = page.get_by_label(name, exact=True).bounding_box()
        assert box is not None
        assert box["height"] >= MIN_TOUCH_TARGET
    search = page.get_by_label("Search descriptions").bounding_box()
    assert search is not None
    assert search["width"] > PHONE_WIDTH * 0.8  # full width


def test_the_phone_unhides_from_the_hidden_view_without_sideways_scrolling(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/transactions")
    page.get_by_role("link", name="Edit transaction").first.click()
    page.get_by_role("button", name="Hide", exact=True).click()
    expect(page.get_by_text("2 transactions")).to_be_visible()

    page.get_by_role("link", name="Show hidden").click()

    expect(page.get_by_role("heading", name="Hidden transactions")).to_be_visible()
    expect(page.get_by_text("EXAMPLE FRESHWAY 3021")).to_be_visible()
    expect(page.get_by_role("link", name="Back to transactions")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE_WIDTH
    button = page.get_by_role("button", name="Unhide EXAMPLE FRESHWAY 3021")
    box = button.bounding_box()
    assert box is not None
    assert box["width"] >= MIN_TOUCH_TARGET
    assert box["height"] >= MIN_TOUCH_TARGET

    button.click()

    expect(page.get_by_text("No hidden transactions")).to_be_visible()
    assert problems == []


def test_the_phone_chooses_a_custom_range_that_a_filter_change_keeps(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/transactions")
    picker = page.get_by_test_id("timeframe-picker")
    for name in ("Week", "Month", "Year", "All time", "Custom range"):
        box = picker.get_by_role("link", name=name, exact=True).bounding_box()
        assert box is not None
        assert min(box["width"], box["height"]) >= MIN_TOUCH_TARGET

    picker.get_by_role("link", name="Year").click()
    expect(page.get_by_test_id("month-label")).to_have_text("2026")
    picker.get_by_role("link", name="Custom range").click()
    page.get_by_label("From").fill("2026-11-27")
    page.get_by_label("To", exact=True).fill("2026-11-28")
    page.get_by_role("button", name="Show", exact=True).click()
    expect(page.get_by_text("2 transactions")).to_be_visible()

    page.get_by_label("Type", exact=True).select_option("purchase")

    page.wait_for_url("**type=purchase*")
    assert "from=2026-11-27" in page.url
    assert "to=2026-11-28" in page.url
    expect(page.get_by_label("From")).to_have_value("2026-11-27")
    expect(page.get_by_text("2 transactions")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE_WIDTH
    assert problems == []


def test_choosing_a_type_filters_at_once_and_the_page_raises_no_console_errors(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/transactions")
    expect(page.get_by_text("3 transactions")).to_be_visible()

    page.get_by_label("Type", exact=True).select_option("refund")

    page.wait_for_url("**/transactions?*type=refund*")
    expect(page.get_by_text("1 transaction ·")).to_be_visible()
    expect(page.get_by_role("link", name="Dashboard").first).to_have_attribute(
        "href", "/dashboard?month=2026-11"
    )
    assert problems == []
