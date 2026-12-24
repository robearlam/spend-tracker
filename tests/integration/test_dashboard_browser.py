"""The dashboard in a real browser: charts under the CSP, phone toggles and the HTMX filter."""

import re
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from tests.fakes.clock import FakeClock
from tests.support.browser import log_in_existing
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
CATEGORIES = [
    "Groceries",
    "Shopping",
    "Subscriptions",
    "Other",
    "Bills & Utilities",
    "Transport & Fuel",
    "Home & Maintenance",
]
MERCHANT_COUNT = 10


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    """Ten merchants over seven categories in November, and one earlier month."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    site.start()
    rows: list[RowSpec] = [
        (
            date(2026, 11, 1 + number),
            f"EXAMPLE MERCHANT {number + 1:02d}",
            100_00 - number * 5_00,
            "purchase",
            CATEGORIES[number % len(CATEGORIES)],
        )
        for number in range(MERCHANT_COUNT)
    ]
    rows.append((date(2026, 10, 12), "EXAMPLE OLD SHOP", 60_00, "purchase", "Groceries"))
    insert_rows(site, rows)


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_both_charts_are_drawn_without_console_errors_and_the_bars_have_width(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/dashboard")

    expect(page.locator("[data-chart]")).to_have_count(2)
    expect(page.locator("[data-chart-ready]")).to_have_count(2)
    expect(page.locator("[data-chart]:not([data-chart-ready])")).to_have_count(0)
    bar = page.locator("[data-percent]").first
    box = bar.bounding_box()
    assert box is not None
    assert box["width"] > 0
    assert problems == []


def test_the_chart_table_is_named_by_the_heading_and_takes_no_room(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/dashboard")

    table = page.get_by_role("table", name="Spend over time")
    expect(table).to_have_count(1)
    box = table.locator("xpath=..").bounding_box()
    assert box is not None
    assert box["width"] <= 1
    assert box["height"] <= 1


def test_on_a_phone_the_extra_categories_and_merchants_open_with_their_buttons(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/dashboard")

    categories = page.get_by_test_id("category-row")
    expect(categories).to_have_count(len(CATEGORIES))
    expect(categories.nth(5)).to_be_hidden()
    show_all = page.get_by_role("button", name="Show all 7 categories")
    expect(show_all).to_have_attribute("aria-expanded", "false")
    show_all.click()
    expect(categories.nth(5)).to_be_visible()
    expect(page.get_by_role("button", name="Show fewer")).to_have_attribute("aria-expanded", "true")

    merchants = page.get_by_test_id("merchant-row")
    expect(merchants).to_have_count(MERCHANT_COUNT)
    expect(merchants.nth(5)).to_be_hidden()
    page.get_by_role("button", name="Show top 10").click()
    expect(merchants.nth(5)).to_be_visible()
    expect(page.get_by_role("button", name="Show top 5")).to_have_attribute("aria-expanded", "true")


def test_the_phone_shows_four_transactions_and_no_merchant_bars(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/dashboard")

    rows = page.get_by_test_id("dashboard-tx-row")
    expect(rows).to_have_count(8)
    assert sum(1 for index in range(8) if rows.nth(index).is_visible()) == 4
    expect(page.locator("[data-percent]").first).to_be_hidden()


def test_searching_the_card_swaps_it_in_place_keeps_focus_and_pushes_the_url(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/dashboard")
    rows = page.get_by_test_id("dashboard-tx-row")
    expect(rows).to_have_count(8)

    search = page.get_by_label("Search descriptions")
    search.click()
    search.press_sequentially("merchant 03")

    expect(rows).to_have_count(1)
    expect(search).to_be_focused()
    expect(page).to_have_url(re.compile(r"q=merchant(\+|%20)03"))
    expect(page.get_by_text("Showing 1 of 1")).to_be_visible()
    expect(page.get_by_test_id("category-row")).to_have_count(len(CATEGORIES))  # table unchanged

    search.fill("zzzz")
    expect(page.get_by_text("No transactions match")).to_be_visible()
    assert problems == []


def test_choosing_a_category_filters_the_card(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    log_in_existing(page)
    page.goto("/dashboard")

    page.get_by_label("Category", exact=True).select_option(label="Shopping")

    rows = page.get_by_test_id("dashboard-tx-row")
    expect(rows).to_have_count(2)  # merchants 02 and 09 are both Shopping
    expect(rows.first).to_contain_text("EXAMPLE MERCHANT 09")
    expect(rows.last).to_contain_text("EXAMPLE MERCHANT 02")
