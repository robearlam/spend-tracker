"""Budgets in a real browser: saving on leaving the field, bar widths, and a phone."""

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

GROCER = f"{starter('groceries').keyword} 1234 SYDNEY"  # a shipped starter rule's merchant

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
PHONE_HEIGHT = 900
MIN_TOUCH_TARGET = 44
ROWS = [
    ("2026-11-03", GROCER, "300.00"),  # Groceries: half of a $600 budget
    ("2026-11-04", "EXAMPLE DINER", "240.00"),  # Eating Out: 120% of a $200 budget
]


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> Site:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(ROWS, teach={"EXAMPLE DINER": "Eating Out & Takeaway"})
    return site


def _record_problems(page: Page) -> list[str]:
    """Console errors and page errors, leaving out the 400 the browser logs for a refused value."""
    problems: list[str] = []
    page.on(
        "console",
        lambda message: (
            problems.append(message.text)
            if message.type == "error" and "status of 400" not in message.text
            else None
        ),
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_a_budget_is_saved_when_the_field_is_left_and_a_bad_one_shows_its_hint(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/categories")
    marker = page.evaluate("document.body.dataset.marker = 'same page'; 'same page'")
    field = page.get_by_label("Monthly budget for Groceries")

    field.fill("600")
    field.press("Tab")
    expect(page.get_by_label("Monthly budget for Groceries")).to_have_value("600")
    # The save went through HTMX: the page was not reloaded, so the marker is still there.
    assert page.evaluate("document.body.dataset.marker") == marker
    page.reload()
    expect(page.get_by_label("Monthly budget for Groceries")).to_have_value("600")

    bad = page.get_by_label("Monthly budget for Groceries")
    bad.fill("abc")
    bad.press("Tab")
    expect(page.get_by_text("Enter an amount greater than zero")).to_be_visible()
    expect(page.get_by_label("Monthly budget for Groceries")).to_have_value("abc")
    # Let HTMX finish settling the swapped-in form before the next edit.
    expect(page.locator("form.htmx-request, form.htmx-settling")).to_have_count(0)

    page.get_by_label("Monthly budget for Groceries").fill("")
    with page.expect_response("**/budgets/*"):
        page.get_by_label("Monthly budget for Groceries").press("Tab")
    page.reload()
    expect(page.get_by_label("Monthly budget for Groceries")).to_have_value("")
    assert problems == []


def test_the_bars_are_as_wide_as_the_share_spent_and_the_over_row_says_so(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    site = _seed(live_app, tmp_path)
    site.set_budget("Groceries", "600")
    site.set_budget("Eating Out & Takeaway", "200")
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/insights?month=2026-11")

    rows = page.get_by_test_id("budget-row")
    expect(rows).to_have_count(2)
    expect(rows.nth(1)).to_contain_text("over budget")
    for index, expected in ((0, 0.5), (1, 1.0)):
        bar = rows.nth(index).locator("i[data-percent]")
        track = bar.locator("xpath=..")
        # The width is set by app.js after load, so wait for it before measuring.
        expect(bar).not_to_have_css("width", "0px")
        bar_box = bar.bounding_box()
        track_box = track.bounding_box()
        assert bar_box is not None
        assert track_box is not None
        assert bar_box["width"] / track_box["width"] == pytest.approx(expected, abs=0.02)
    # Nothing in the markup the server sent carries a style attribute (the CSP forbids them).
    assert "style=" not in page.request.get("/insights?month=2026-11").text()
    assert problems == []


def test_on_a_phone_the_budget_controls_are_touch_sized(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": PHONE_HEIGHT})
    log_in_existing(page)

    page.goto("/categories")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    field = page.get_by_label("Monthly budget for Groceries").bounding_box()
    assert field is not None
    assert field["height"] >= MIN_TOUCH_TARGET

    page.goto("/insights?month=2026-11")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    button = page.get_by_test_id("suggest-budgets").bounding_box()
    assert button is not None
    assert button["height"] >= MIN_TOUCH_TARGET
    assert problems == []
