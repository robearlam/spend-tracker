"""The import pages in a real browser: file list, drop zone, reading state, phone width, CSP."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support import statements
from tests.support.browser import log_in

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390
SUBMIT_GUARD = (
    "document.querySelector('[data-upload-form]')"
    ".addEventListener('submit', (event) => event.preventDefault())"
)


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def _two_statements(tmp_path: Path) -> list[Path]:
    return [
        statements.layout_a(tmp_path, "november.pdf"),
        statements.layout_c(tmp_path, "december.pdf"),
    ]


def test_chosen_files_are_listed_and_can_be_removed(page: Page, tmp_path: Path) -> None:
    log_in(page)
    problems = _record_problems(page)
    page.goto("/import")
    read = page.get_by_role("button", name="Read statements")
    expect(read).to_be_hidden()  # nothing chosen yet

    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path))

    expect(page.get_by_text("2 files selected")).to_be_visible()
    expect(page.get_by_text("november.pdf")).to_be_visible()
    expect(page.get_by_text("december.pdf")).to_be_visible()
    expect(read).to_be_enabled()

    page.get_by_role("button", name="Remove november.pdf").click()

    expect(page.get_by_text("1 file selected")).to_be_visible()
    expect(page.get_by_text("november.pdf")).to_have_count(0)
    page.get_by_role("button", name="Remove december.pdf").click()
    expect(read).to_be_hidden()
    assert problems == []


def test_submitting_shows_the_reading_state(page: Page, tmp_path: Path) -> None:
    log_in(page)
    page.goto("/import")
    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path))
    page.evaluate(SUBMIT_GUARD)  # added after app.js's own handler: keep the page to look at it

    page.get_by_role("button", name="Read statements").click()

    reading = page.get_by_role("button", name="Reading 2 statements…")
    expect(reading).to_be_visible()
    expect(reading).to_be_disabled()


def test_a_single_file_reads_as_one_statement(page: Page, tmp_path: Path) -> None:
    log_in(page)
    page.goto("/import")
    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path)[0])
    page.evaluate(SUBMIT_GUARD)

    page.get_by_role("button", name="Read statements").click()

    expect(page.get_by_role("button", name="Reading 1 statement…")).to_be_disabled()


def test_dropping_files_adds_only_the_pdfs(page: Page) -> None:
    log_in(page)
    page.goto("/import")
    dropped = page.evaluate_handle(
        """() => {
            const data = new DataTransfer();
            data.items.add(new File(['%PDF-1.7'], 'dropped.pdf', {type: 'application/pdf'}));
            data.items.add(new File(['hello'], 'notes.txt', {type: 'text/plain'}));
            return data;
        }"""
    )

    page.dispatch_event("[data-drop-zone]", "drop", {"dataTransfer": dropped})

    expect(page.get_by_text("1 file selected")).to_be_visible()
    expect(page.get_by_text("dropped.pdf")).to_be_visible()
    expect(page.get_by_text("notes.txt")).to_have_count(0)


def test_upload_preview_and_import_through_the_pages(page: Page, tmp_path: Path) -> None:
    log_in(page)
    problems = _record_problems(page)
    page.goto("/import")
    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path))

    page.get_by_role("button", name="Read statements").click()

    page.wait_for_url("**/import/preview/**")
    expect(page.get_by_role("heading", name="Check before importing")).to_be_visible()
    expect(page.get_by_text("november.pdf")).to_be_visible()
    import_button = page.get_by_role("button", name=re.compile(r"^Import \d+ transactions$"))
    expect(import_button).to_be_enabled()
    expect(import_button).to_have_css("background-color", "rgb(15, 118, 110)")

    import_button.click()

    page.wait_for_url("**/import/done/**")
    expect(
        page.get_by_role("heading", name=re.compile(r"^Imported \d+ transactions$"))
    ).to_be_visible()
    expect(page.get_by_role("link", name="Go to dashboard")).to_be_visible()
    assert problems == []


def test_cancel_returns_to_the_upload_page(page: Page, tmp_path: Path) -> None:
    log_in(page)
    page.goto("/import")
    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path)[1])
    page.get_by_role("button", name="Read statements").click()
    page.wait_for_url("**/import/preview/**")

    page.get_by_role("button", name="Cancel").click()

    page.wait_for_url("**/import")
    expect(page.get_by_role("heading", name="Import statements")).to_be_visible()
    expect(page.get_by_text("Recent imports")).to_have_count(0)


def test_pages_fit_a_phone_without_sideways_scrolling(page: Page, tmp_path: Path) -> None:
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 844})
    log_in(page)
    page.goto("/import")
    page.locator("input[type=file]").set_input_files(_two_statements(tmp_path))
    expect(page.get_by_text("2 files selected")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    page.get_by_role("button", name="Read statements").click()
    page.wait_for_url("**/import/preview/**")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    expect(
        page.get_by_role("button", name=re.compile(r"^Import \d+ transactions$"))
    ).to_be_visible()

    page.get_by_role("button", name=re.compile(r"^Import \d+ transactions$")).click()
    page.wait_for_url("**/import/done/**")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
