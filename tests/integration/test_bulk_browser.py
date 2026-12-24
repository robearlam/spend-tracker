"""Bulk selection in a real browser: unticking after "Select all matching", and the phone."""

from pathlib import Path
from typing import Literal

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import log_in_existing
from tests.support.builders import CAFE_ROWS, Builders
from tests.support.site import Site

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
MIN_TOUCH_TARGET = 44


def _seed(site: Site, directory: Path) -> None:
    site.start()
    Builders(site, directory).import_rows(CAFE_ROWS)


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_unticking_after_select_all_matching_applies_to_the_ticked_rows_only(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    _seed(live_site, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/transactions?year=2026")
    page.get_by_test_id("select-all").check()
    page.get_by_role("button", name="Select all 60 matching transactions").click()
    expect(page.get_by_test_id("bulk-count")).to_have_text("60 selected")

    page.get_by_test_id("row-select").first.uncheck()

    expect(page.get_by_test_id("bulk-count")).to_have_text("49 selected")
    expect(page.get_by_test_id("bulk-select-matching")).to_be_hidden()
    expect(page.locator("input[name=all_matching]")).to_have_count(0)
    assert page.get_by_test_id("select-all").evaluate("box => box.indeterminate")

    bar = page.get_by_test_id("bulk-bar")
    bar.get_by_label("New category").select_option(label="Shopping")
    bar.get_by_role("button", name="Apply").click()

    expect(page.get_by_test_id("toast")).to_have_text("49 transactions moved to Shopping.")
    expect(bar).to_be_hidden()
    assert [row.category for row in live_site.transactions()].count("Shopping") == 49
    assert problems == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_phone_ticks_rows_without_opening_the_drawer(
    page: Page, live_site: Site, tmp_path: Path, scheme: Literal["light", "dark"]
) -> None:
    _seed(live_site, tmp_path)
    problems = _record_problems(page)
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 900})
    log_in_existing(page)
    page.goto("/transactions?year=2026")
    row = page.get_by_test_id("row-select").first

    for target in (row.locator("xpath=.."), page.get_by_test_id("select-all").locator("xpath=..")):
        box = target.bounding_box()
        assert box is not None
        assert box["width"] >= MIN_TOUCH_TARGET
        assert box["height"] >= MIN_TOUCH_TARGET
    # A tap at the corner of the 44 px area, outside the drawn box, still ticks the row.
    row.locator("xpath=..").click(position={"x": 3, "y": 3})

    expect(row).to_be_checked()
    expect(page.get_by_test_id("bulk-count")).to_have_text("1 selected")
    expect(page.get_by_role("dialog")).to_have_count(0)

    page.get_by_test_id("select-all").check()
    expect(page.get_by_test_id("bulk-count")).to_have_text("50 selected")
    page.get_by_test_id("select-all").uncheck()
    expect(page.get_by_test_id("bulk-bar")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE_WIDTH
    assert problems == []
