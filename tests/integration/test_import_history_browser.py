"""Import history in a real browser: the delete dialog (open, Escape, confirm), the phone layout
and the absence of CSP problems."""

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


def test_escape_closes_the_dialog_and_focus_returns_to_the_button(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/import/history")

    opener = page.get_by_role("link", name="Delete this import")
    opener.click()
    dialog = page.get_by_role("dialog", name="Delete import")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text(
        "Delete this import and its 2 transactions? This can't be undone."
    )

    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(opener).to_be_focused()
    assert problems == []


def test_confirming_deletes_the_import_and_shows_the_alert(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/import/history")
    expect(page.get_by_text("2 imported, 0 duplicates")).to_be_visible()

    page.get_by_role("link", name="Delete this import").click()
    page.get_by_role("dialog", name="Delete import").get_by_role("button", name="Delete").click()

    expect(page.get_by_role("status")).to_have_text(
        "Import deleted. You can import its statements again."
    )
    expect(page.get_by_text("No imports yet")).to_be_visible()
    assert problems == []


def test_a_phone_shows_cards_with_a_full_width_delete_button(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    page.set_viewport_size({"width": 390, "height": 844})
    log_in_existing(page)
    page.goto("/import/history")

    expect(page.get_by_role("columnheader", name="Files")).to_be_hidden()
    button = page.get_by_role("link", name="Delete this import")
    expect(button).to_be_visible()
    box = button.bounding_box()
    card = page.get_by_test_id("import-row").bounding_box()
    assert box is not None
    assert card is not None
    assert box["height"] >= 44
    # Full width: the button fills the card's inner width (the card has 16 px padding each side).
    assert abs(box["width"] - (card["width"] - 32)) <= 2
    assert problems == []
