"""The Reporting chart in a real browser: drawing under the CSP, presses and the hidden table."""

import re
from datetime import date
from pathlib import Path
from typing import Literal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, expect

from tests.fakes.clock import FakeClock
from tests.support.browser import log_in_existing
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

pytestmark = pytest.mark.browser

ROWS: list[RowSpec] = [
    (date(2026, 10, 5), "EXAMPLE GROCER", 30000, "purchase", "Groceries"),
    (date(2026, 11, 5), "EXAMPLE GROCER", 20000, "purchase", "Groceries"),
    (date(2026, 11, 20), "EXAMPLE TAILOR", 5000, "purchase", "Shopping"),
]


LONG_MERCHANT = "EXAMPLESUPERCALIFRAGILISTICWHOLESALEGROCERYEMPORIUMANDPROVIDORE"


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _open(
    page: Page, live_app: FastAPI, tmp_path: Path, path: str, rows: list[RowSpec] = ROWS
) -> list[str]:
    """Seed, log in and open ``path``; returns the console errors as they arrive."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    site.start()
    insert_rows(site, rows)
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    log_in_existing(page)
    page.goto(path)
    return problems


def _canvas(page: Page) -> Locator:
    """The "Spend over time" chart."""
    section = page.get_by_role("region", name="Spend over time")
    canvas = section.locator("[data-chart-ready] canvas")
    expect(canvas).to_be_visible()
    return canvas


def _press_column(canvas: Locator, column: int, columns: int) -> None:
    box = canvas.bounding_box()
    assert box is not None
    canvas.click(position={"x": box["width"] * (column + 0.5) / columns, "y": box["height"] / 2})


def test_the_chart_is_drawn_and_its_table_takes_no_room_until_a_link_is_focused(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    problems = _open(page, live_app, tmp_path, "/reporting?year=2026")
    _canvas(page)

    table = page.get_by_role("table", name="Spend over time")
    expect(table).to_have_count(1)
    holder = table.locator("xpath=..")
    box = holder.bounding_box()
    assert box is not None
    assert (box["width"] <= 1, box["height"] <= 1) == (True, True)

    table.get_by_role("link", name="Nov").focus()
    shown = holder.bounding_box()
    assert shown is not None
    assert shown["height"] > 100
    assert problems == []


def test_pressing_a_day_column_stays_on_the_page(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    problems = _open(page, live_app, tmp_path, "/reporting?month=2026-11")
    canvas = _canvas(page)

    _press_column(canvas, 15, 30)
    page.wait_for_load_state()

    expect(page).to_have_url(re.compile(r"/reporting\?month=2026-11$"))
    assert problems == []


def test_pressing_a_month_column_keeps_the_category(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _open(page, live_app, tmp_path, "/reporting?year=2026")
    page.get_by_test_id("category-filter").select_option(label="Groceries")
    expect(page).to_have_url(re.compile(r"category=\d+"))

    _press_column(_canvas(page), 9, 12)

    expect(page).to_have_url(re.compile(r"/reporting\?month=2026-10&category=\d+$"))
    expect(page.get_by_test_id("month-label")).to_have_text("October 2026")


def test_on_a_phone_the_chart_draws_without_errors(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    page.set_viewport_size({"width": 390, "height": 900})
    problems = _open(page, live_app, tmp_path, "/reporting?month=2026-11")

    _canvas(page)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert problems == []


def test_page_links_swap_inside_the_opened_merchant(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    rows: list[RowSpec] = [
        (date(2026, 11, 5), "EXAMPLE GROCER", 100 + number, "purchase", "Groceries")
        for number in range(51)
    ]
    problems = _open(page, live_app, tmp_path, "/reporting?month=2026-11", rows)
    merchant = page.get_by_test_id("report-merchant-row").first
    listed = merchant.get_by_test_id("report-transaction-row")

    merchant.get_by_test_id("report-merchant-name").click()
    expect(listed).to_have_count(50)
    merchant.get_by_role("link", name="Next page").click()

    expect(listed).to_have_count(1)
    expect(merchant.get_by_test_id("range")).to_have_text("51\u201351 of 51")
    expect(page).to_have_url(re.compile(r"/reporting\?month=2026-11$"))
    expect(page.get_by_test_id("report-total")).to_have_count(1)
    assert problems == []


@pytest.mark.parametrize("width", [390, 1024, 1440])
def test_an_opened_merchant_with_a_long_name_fits(
    page: Page, live_app: FastAPI, tmp_path: Path, width: int
) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    rows: list[RowSpec] = [
        *ROWS,
        (date(2026, 11, 21), LONG_MERCHANT, 123456700, "purchase", "Groceries"),
    ]
    problems = _open(page, live_app, tmp_path, "/reporting?month=2026-11", rows)
    merchant = page.get_by_test_id("report-merchant-row").first

    merchant.get_by_test_id("report-merchant-name").click()

    expect(merchant.get_by_test_id("report-transaction-row")).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    breakdown = page.get_by_role("region", name="Breakdown").bounding_box()
    top = page.get_by_role("region", name="Top merchants").bounding_box()
    assert breakdown is not None
    assert top is not None
    if width == 390:
        assert top["y"] >= breakdown["y"] + breakdown["height"]  # stacked
    else:
        assert top["x"] >= breakdown["x"] + breakdown["width"]  # beside
    assert problems == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [390, 1440])
def test_the_breakdown_fits_and_both_charts_draw(
    page: Page,
    live_app: FastAPI,
    tmp_path: Path,
    width: int,
    scheme: Literal["light", "dark"],
) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(color_scheme=scheme)
    rows: list[RowSpec] = [
        *ROWS,
        (date(2026, 11, 21), LONG_MERCHANT, 123456700, "purchase", "Groceries"),
    ]
    problems = _open(page, live_app, tmp_path, "/reporting?month=2026-11", rows)
    page.get_by_role("link", name="Groceries").click()
    expect(page).to_have_url(re.compile(r"category=\d+"))

    breakdown = page.get_by_role("region", name="Breakdown")
    expect(breakdown.locator("[data-chart-ready] canvas")).to_be_visible()
    _canvas(page)
    expect(breakdown.get_by_test_id("breakdown-row")).to_have_count(2)
    name = breakdown.get_by_test_id("breakdown-name").first
    expect(name).to_have_text(LONG_MERCHANT)
    assert page.evaluate("document.documentElement.scrollWidth") <= width

    chart = breakdown.locator("[data-chart]").bounding_box()
    table = breakdown.get_by_role("table").bounding_box()
    spend = breakdown.get_by_test_id("breakdown-spend").first.bounding_box()
    share = breakdown.get_by_test_id("breakdown-share").first.bounding_box()
    change = breakdown.get_by_test_id("breakdown-change").first.bounding_box()
    assert chart is not None
    assert table is not None
    assert spend is not None
    assert share is not None
    assert change is not None
    if width == 390:
        assert table["y"] >= chart["y"] + chart["height"]  # stacked
        assert share["y"] >= spend["y"] + spend["height"] - 1  # the second line
        assert abs(share["y"] - change["y"]) < 2
    else:
        assert table["x"] >= chart["x"] + chart["width"]  # beside
        assert abs(share["y"] - spend["y"]) < 2
    assert spend["x"] + spend["width"] <= width
    assert problems == []
