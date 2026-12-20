"""Renders each designed screen for QA (ADR-005, D-041).

One test per mockup in ``factory/design/screens/``, named exactly like its PNG. Each saves a
full-page screenshot to ``factory/screens/<name>.png`` (git-ignored) in the light colour scheme,
1440 px wide, or 390 px wide for ``-phone`` names. A screen whose feature is not delivered yet is
skipped as pending; the delivering task adds its route here and drops the pending mark.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Page

from tests.support.browser import create_account, log_in
from tests.support.site import USERNAME

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "factory" / "screens"
DESKTOP_WIDTH = 1440
PHONE_WIDTH = 390
VIEWPORT_HEIGHT = 900

# Delivered screens: mockup name -> the path that renders it.
DELIVERED = {
    "create-account": "/setup",  # rendered before any account exists
    "login": "/login",  # rendered after one failed attempt, as the mockup shows it
    "dashboard-empty": "/dashboard",  # rendered after logging in
}

# Screens that need a logged-in session first.
NEEDS_LOGIN = {"dashboard-empty"}

# Screens still to build: mockup name -> the feature that delivers it.
PENDING = {
    "dashboard": "F6 dashboard",
    "dashboard-phone": "F6 dashboard",
    "transactions": "F4 transactions",
    "transaction-edit": "F4 transactions",
    "transactions-phone": "F4 transactions",
    "import-upload": "F2 import",
    "import-preview": "F2 import",
    "import-error": "F2 import",
    "import-done": "F2 import",
    "review": "F5 review",
    "review-empty": "F5 review",
    "review-phone": "F5 review",
    "insights": "F7 insights",
    "insights-phone": "F7 insights",
    "categories": "F4 categories",
    "settings": "F9 settings",
}

SCREENS = [
    *(pytest.param(name, id=name) for name in DELIVERED),
    *(
        pytest.param(name, id=name, marks=pytest.mark.skip(reason=f"pending: {feature}"))
        for name, feature in PENDING.items()
    ),
]


def _fail_a_login(page: Page) -> None:
    """Create the account and get one wrong-password error, then retype a password."""
    create_account(page)  # ends on /login
    password = page.get_by_label("Password", exact=True)
    page.get_by_label("Username").fill(USERNAME)
    password.fill("not-the-password")
    page.get_by_role("button", name="Log in").click()
    page.get_by_role("alert").wait_for()
    password.fill("not-the-pass12")  # the mockup shows a typed password in the focused field


@pytest.mark.screens
@pytest.mark.browser
@pytest.mark.parametrize("name", SCREENS)
def test_screen(name: str, page: Page) -> None:
    width = PHONE_WIDTH if name.endswith("-phone") else DESKTOP_WIDTH
    page.set_viewport_size({"width": width, "height": VIEWPORT_HEIGHT})
    if name == "login":
        _fail_a_login(page)  # leaves the page on /login with the error showing
    else:
        if name in NEEDS_LOGIN:
            log_in(page)
        page.goto(DELIVERED[name])
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=OUTPUT_DIR / f"{name}.png", full_page=True)
