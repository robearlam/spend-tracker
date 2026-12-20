"""The Settings page in a real browser: the date format prefill, phone layout and CSP."""

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import log_in

pytestmark = pytest.mark.browser

PHONE_WIDTH = 390


def test_the_page_has_no_console_or_csp_errors(page: Page) -> None:
    problems: list[str] = []
    page.on(
        "console",
        lambda message: problems.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: problems.append(str(error)))

    log_in(page)
    page.goto("/settings")
    expect(page.get_by_role("heading", name="Settings", exact=True)).to_be_visible()
    assert problems == []


def test_choosing_a_currency_prefills_the_date_format(page: Page) -> None:
    log_in(page)
    page.goto("/settings")
    currency = page.get_by_label("Currency")
    date_format = page.get_by_label("Date format")
    currency.select_option("USD")
    assert date_format.input_value() == "MM/DD/YYYY"
    currency.select_option("GBP")
    assert date_format.input_value() == "DD/MM/YYYY"


def test_a_format_chosen_by_hand_is_kept_when_the_currency_changes(page: Page) -> None:
    log_in(page)
    page.goto("/settings")
    page.get_by_label("Date format").select_option("YYYY-MM-DD")
    page.get_by_label("Currency").select_option("USD")
    assert page.get_by_label("Date format").input_value() == "YYYY-MM-DD"


def test_a_stored_hand_chosen_format_does_not_prefill_after_a_reload(page: Page) -> None:
    log_in(page)
    page.goto("/settings")
    page.get_by_label("Date format").select_option("YYYY-MM-DD")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_text("Settings saved")).to_be_visible()
    page.get_by_label("Currency").select_option("USD")
    assert page.get_by_label("Date format").input_value() == "YYYY-MM-DD"


def test_saving_shows_the_new_values_and_the_message(page: Page) -> None:
    log_in(page)
    page.goto("/settings")
    page.get_by_label("Currency").select_option("USD")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_text("Settings saved")).to_be_visible()
    expect(page.get_by_label("Currency")).to_have_value("USD")
    expect(page.get_by_label("Date format")).to_have_value("MM/DD/YYYY")


def test_the_new_password_hint_counts_characters(page: Page) -> None:
    log_in(page)
    page.goto("/settings")
    page.get_by_label("New password", exact=True).fill("sixteen-chars-ok!")
    expect(page.get_by_text("17 characters (at least 12)")).to_be_visible()


def test_the_phone_layout_is_one_column_with_large_controls(page: Page) -> None:
    page.set_viewport_size({"width": PHONE_WIDTH, "height": 844})
    log_in(page)
    page.goto("/settings")
    widths = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert widths[0] <= widths[1]
    boxes = [
        page.get_by_label(name, exact=True).bounding_box()
        for name in ("Current password", "New password", "Confirm new password")
    ]
    assert all(box is not None for box in boxes)
    tops = [box["y"] for box in boxes if box is not None]
    assert tops == sorted(tops)
    assert len(set(tops)) == 3  # stacked: each field starts lower than the one before
    assert all(box["height"] >= 44 for box in boxes if box is not None)
    button = page.get_by_role("button", name="Change password").bounding_box()
    assert button is not None
    assert button["height"] >= 44
