"""The Reporting chart in a real browser: drawing under the CSP, presses and the hidden table."""

import re
from datetime import date
from pathlib import Path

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


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _open(page: Page, live_app: FastAPI, tmp_path: Path, path: str) -> list[str]:
    """Seed, log in and open ``path``; returns the console errors as they arrive."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    site.start()
    insert_rows(site, ROWS)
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
    canvas = page.locator("[data-chart-ready] canvas")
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
