"""Insights in a real browser: "Not relevant" swaps the page in place, with a toast and Undo."""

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

MONTHS = ["2026-08", "2026-09", "2026-10", "2026-11"]
ROWS = [(f"{month}-05", "EXAMPLE STREAM ONE", "16.99") for month in MONTHS] + [
    (f"{month}-08", "EXAMPLE STREAM TWO", "13.99") for month in MONTHS
]


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> None:
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    site.start()
    Builders(site, directory).import_rows(ROWS)


def _record_problems(page: Page) -> list[str]:
    """Console errors (a CSP violation among them) and page errors."""
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_not_relevant_swaps_the_entry_out_with_a_toast_and_undo_brings_it_back(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/insights?month=2026-11")
    marker = page.evaluate("document.body.dataset.marker = 'same page'; 'same page'")
    rows = page.get_by_test_id("subscription-row")
    expect(rows).to_have_count(2)
    name = rows.first.get_by_test_id("subscription-merchant").inner_text()

    rows.first.get_by_role("button", name="Not relevant").click()

    expect(rows).to_have_count(1)
    expect(page.get_by_test_id("subscription-merchant").filter(has_text=name)).to_have_count(0)
    toast = page.get_by_test_id("toast")
    expect(toast).to_be_visible()
    expect(toast.get_by_test_id("toast-detail")).to_have_text(name)
    assert page.evaluate("document.body.dataset.marker") == marker  # swapped, not reloaded

    toast.get_by_role("button", name="Undo").click()

    expect(rows).to_have_count(2)
    expect(page.get_by_test_id("subscription-merchant").filter(has_text=name)).to_have_count(1)
    assert page.evaluate("document.body.dataset.marker") == marker
    assert problems == []


def test_dismissing_and_undoing_leave_the_suggest_form_open_with_what_was_typed(
    page: Page, live_app: FastAPI, tmp_path: Path
) -> None:
    _seed(live_app, tmp_path)
    problems = _record_problems(page)
    log_in_existing(page)
    page.goto("/insights?month=2026-11&suggest=1")
    marker = page.evaluate("document.body.dataset.marker = 'same page'; 'same page'")
    form = page.get_by_test_id("suggest-form")
    expect(form).to_be_visible()
    amount = form.get_by_test_id("budget-input").first
    amount.fill("123")
    rows = page.get_by_test_id("subscription-row")

    rows.first.get_by_role("button", name="Not relevant").click()

    expect(rows).to_have_count(1)
    expect(page.get_by_test_id("suggest-form")).to_be_visible()
    expect(page.get_by_test_id("suggest-form").get_by_test_id("budget-input").first).to_have_value(
        "123"
    )
    assert page.evaluate("document.body.dataset.marker") == marker

    page.get_by_test_id("toast").get_by_role("button", name="Undo").click()

    expect(rows).to_have_count(2)
    expect(page.get_by_test_id("suggest-form")).to_be_visible()
    expect(page.get_by_test_id("suggest-form").get_by_test_id("budget-input").first).to_have_value(
        "123"
    )
    assert problems == []
