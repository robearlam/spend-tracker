"""The framed page in a real browser: styled, clean under the CSP, and the Log out button."""

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import create_account, log_in

pytestmark = pytest.mark.browser


def _record_problems(page: Page) -> list[str]:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))
    return problems


def test_dashboard_is_styled_and_has_no_console_errors(page: Page) -> None:
    log_in(page)
    problems = _record_problems(page)

    page.goto("/dashboard")

    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    expect(page.get_by_role("link", name="Import statements")).to_be_visible()
    primary = page.get_by_role("link", name="Import statements")
    # The accent colour from tokens.css (#0f766e) proves the compiled stylesheet loaded.
    expect(primary).to_have_css("background-color", "rgb(15, 118, 110)")
    assert problems == []


def test_the_login_page_has_no_console_or_csp_errors(page: Page) -> None:
    create_account(page)  # ends on /login
    problems = _record_problems(page)
    page.reload()
    expect(page.get_by_role("heading", name="Log in")).to_be_visible()
    assert problems == []


def test_logout_button_ends_the_session(page: Page) -> None:
    log_in(page)
    problems = _record_problems(page)
    expect(page.get_by_text("Signed in as owner").first).to_be_visible()

    page.get_by_role("button", name="Log out").first.click()

    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Log in")).to_be_visible()
    page.goto("/dashboard")
    page.wait_for_url("**/login")
    assert problems == []
