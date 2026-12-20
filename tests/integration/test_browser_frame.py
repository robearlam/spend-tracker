"""The framed page in a real browser: styled, and clean under the Content Security Policy."""

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import create_account

pytestmark = pytest.mark.browser


def test_dashboard_is_styled_and_has_no_console_errors(page: Page) -> None:
    # Account creation ends on /login, which is a 404 until login exists; listen after that.
    create_account(page)
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))

    page.goto("/")

    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    expect(page.get_by_role("link", name="Import statements")).to_be_visible()
    primary = page.get_by_role("link", name="Import statements")
    # The accent colour from tokens.css (#0f766e) proves the compiled stylesheet loaded.
    expect(primary).to_have_css("background-color", "rgb(15, 118, 110)")
    assert problems == []
