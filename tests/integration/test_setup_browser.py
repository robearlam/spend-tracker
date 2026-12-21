"""The create-account page in a real browser: scripts, CSP, phone width, keyboard."""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390


def test_the_page_has_no_console_or_csp_errors(page: Page) -> None:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))

    page.goto("/setup")
    expect(page.get_by_role("heading", name="Create your account")).to_be_visible()
    assert problems == []


def test_the_password_hint_counts_characters_once_long_enough(page: Page) -> None:
    page.goto("/setup")
    password = page.get_by_label("Password", exact=True)
    expect(page.get_by_text("At least 12 characters")).to_be_visible()
    password.fill("short")
    expect(page.get_by_text("At least 12 characters")).to_be_visible()
    password.fill("sixteen-chars-ok!")
    expect(page.get_by_text("17 characters (at least 12)")).to_be_visible()
    password.fill("short")
    expect(page.get_by_text("At least 12 characters")).to_be_visible()


def test_the_hint_counts_characters_not_utf16_units(page: Page) -> None:
    page.goto("/setup")
    password = page.get_by_label("Password", exact=True)
    password.fill("\U0001f600" * 6)
    expect(page.get_by_text("At least 12 characters")).to_be_visible()
    password.fill("\U0001f600" * 12)
    expect(page.get_by_text("12 characters (at least 12)")).to_be_visible()


def test_the_phone_layout_does_not_scroll_sideways(page: Page) -> None:
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 844})
    page.goto("/setup")
    widths = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert widths[0] <= widths[1]
    box = page.get_by_role("button", name="Create account").bounding_box()
    assert box is not None
    assert box["height"] >= 44


def test_the_button_is_reachable_by_keyboard(page: Page) -> None:
    page.goto("/setup")
    page.get_by_label("Username").focus()
    for _ in range(5):  # password, confirm, currency, date format, then the button
        page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Create account")).to_be_focused()


def test_a_short_password_shows_the_error_under_the_field(page: Page) -> None:
    page.goto("/setup")
    page.get_by_label("Username").fill("owner")
    page.get_by_label("Password", exact=True).fill("short")
    page.get_by_label("Confirm password").fill("short")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("Password must be at least 12 characters")).to_be_visible()
    expect(page.get_by_label("Username")).to_have_value("owner")
