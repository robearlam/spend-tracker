"""The edit drawer's date, amount and merchant fields in a real browser: Escape, focus and the
rename question."""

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


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(
        [
            ("2026-11-28", "SQ *EXAMPLE PROVIDORE HILLTON", "76.40"),
            ("2026-11-27", "SQ *EXAMPLE PROVIDORE NORTHTOWN", "38.50"),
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


def test_on_a_phone_the_four_footer_buttons_fit_and_hide_removes_the_row(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": 390, "height": 844})
    log_in_existing(page)
    page.goto("/transactions")
    rows = page.get_by_test_id("tx-row")
    expect(rows).to_have_count(2)

    page.get_by_role("link", name="Edit transaction").first.click()
    drawer = page.get_by_role("dialog", name="Edit transaction")
    footer = [
        drawer.get_by_test_id("transaction-delete"),
        drawer.get_by_test_id("transaction-hide"),
        drawer.get_by_role("link", name="Cancel"),
        drawer.get_by_role("button", name="Save"),
    ]
    tops = set()
    for control in footer:
        expect(control).to_be_in_viewport(ratio=1)
        box = control.bounding_box()
        assert box is not None
        assert box["x"] >= 0
        assert box["x"] + box["width"] <= 390
        tops.add(box["y"])
    assert len(tops) == 1  # one row, nothing wrapped

    footer[1].click()

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(rows).to_have_count(1)
    assert problems == []


def test_escape_closes_the_drawer_and_returns_focus_to_the_row_control(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/transactions")

    opener = page.get_by_role("link", name="Edit transaction").first
    opener.click()
    expect(page.get_by_role("dialog", name="Edit transaction")).to_be_visible()

    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(opener).to_be_focused()
    assert problems == []


def test_the_rename_question_closes_alone_on_escape_and_yes_renames_everything(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/transactions")
    page.get_by_role("link", name="Edit transaction").first.click()
    drawer = page.get_by_role("dialog", name="Edit transaction")

    drawer.get_by_label("Merchant name").fill("Hilltop Deli")
    drawer.get_by_role("button", name="Save").click()

    question = page.get_by_role("dialog", name="Rename all 2 transactions", exact=False)
    expect(question).to_be_visible()
    expect(question).to_contain_text('and future ones, to "Hilltop Deli"?')

    page.keyboard.press("Escape")

    expect(question).to_have_count(0)
    expect(drawer).to_be_visible()
    expect(drawer.get_by_label("Merchant name")).to_be_focused()
    expect(drawer.get_by_label("Merchant name")).to_have_value("Hilltop Deli")

    drawer.get_by_role("button", name="Save").click()
    page.get_by_role("button", name="Yes").click()

    expect(page.get_by_role("dialog")).to_have_count(0)
    page.goto("/categories")
    expect(page.get_by_text("Merchant aliases")).to_be_visible()
    expect(page.get_by_text("Hilltop Deli")).to_be_visible()
    assert problems == []
