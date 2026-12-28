"""Renders each designed screen for QA (ADR-005, D-041).

One test per mockup in ``factory/design/screens/``, named exactly like its PNG, and one for each
designed page without a mockup (Reporting, design standard section 8). Each saves a
full-page screenshot to ``factory/screens/<name>.png`` (git-ignored) in the light colour scheme,
1440 px wide, or 390 px wide for ``-phone`` names. A screen whose feature is not delivered yet is
skipped as pending; the delivering task adds its route here and drops the pending mark.
"""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from tests.fakes.clock import FakeClock
from tests.support.browser import create_account, log_in, log_in_existing
from tests.support.builders import Builders, DesignStatements
from tests.support.site import USERNAME, Site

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
    "dashboard": "/dashboard",  # the latest month of the fictional history
    "dashboard-phone": "/dashboard",  # the same, as a single column
    "import-upload": "/import",  # two statements chosen, with earlier imports listed
    "import-preview": "/import",  # two statements read, before anything is saved
    "import-error": "/import",  # a scanned PDF that could not be read
    "import-done": "/import",  # the preview confirmed
    "settings": "/settings",  # after the mockups' fictional history is imported
    "transactions": "/transactions",  # the latest month of the fictional history
    "transactions-phone": "/transactions",  # the same, as a list of cards under day headings
    "transaction-edit": "/transactions?month=2026-11",  # the drawer open, category changed
    "categories": "/categories",  # history imported and two merchants taught
    "review": "/review",  # the history, plus payments no rule could categorise
    "review-phone": "/review",  # the same, as stacked cards
    "review-empty": "/review",  # nothing imported, so nothing to review
    "insights": "/insights",  # the history, plus an interest charge in the latest month
    "insights-phone": "/insights",  # the same, as a single column
    "reporting": "/reporting?open=1",  # the busy November, one merchant open (no mockup)
    "reporting-phone": "/reporting?open=1",  # the same, as a single column
}

# Screens that need a logged-in session first.
NEEDS_LOGIN = {"dashboard-empty", "review-empty"}

# Screens that show flagged payments: the history plus these (date, description, amount).
NEEDS_FLAGS = {"review", "review-phone"}
FLAGGED_PAYMENTS = [
    ("2026-11-19", "ACME WIDGETS PTY", "45.00"),
    ("2026-11-12", "ACME WIDGETS PTY", "19.50"),  # with the one above, a merchant's group card
    ("2026-11-22", "BAYSIDE PLUMBING SUPPLIES", "264.00"),
    ("2026-11-08", "STREAMBOX.COM", "18.99"),
]

# Screens that need the mockups' fictional history imported first (``seed_design_dataset``).
NEEDS_SEED = {"import-upload", "import-preview", "import-error", "import-done"}

# Screens that need the history imported, then are simply opened by their path.
NEEDS_HISTORY = {
    "settings",
    "transactions",
    "transactions-phone",
}

# The budgets the dashboard, Insights and Categories & Rules mockups show.
DESIGN_BUDGETS = {"Groceries": "900", "Eating Out & Takeaway": "400", "Shopping": "450"}

# November spending for the Insights screens, against those budgets: under, over and under again
# (day, description, amount, keyword, category).
BUDGETED_NOVEMBER = [
    (14, "FRESHWAY SUPERMARKET 3021", "842.30", "FRESHWAY", "Groceries"),
    (15, "LANTERN NOODLE HOUSE", "486.75", "LANTERN", "Eating Out & Takeaway"),
    (16, "PAPERBARK HOME STORE", "401.15", "PAPERBARK", "Shopping"),
]

# Screens that need the history and a busier November, taught to the app (dashboard, Reporting).
NEEDS_BUSY_MONTH = {"dashboard", "dashboard-phone", "reporting", "reporting-phone"}

# November's fictional purchases for those: (day, description, amount, keyword, category).
BUSY_NOVEMBER = [
    (28, "FRESHWAY SUPERMARKET 3021", "76.40", "FRESHWAY", "Groceries"),
    (27, "LANTERN NOODLE HOUSE", "38.50", "LANTERN", "Eating Out & Takeaway"),
    (24, "CITY POWER & GAS", "286.40", "CITY POWER", "Bills & Utilities"),
    (22, "BAYSIDE PLUMBING SUPPLIES", "264.00", "BAYSIDE", "Home & Maintenance"),
    (20, "METRO FUEL 0412", "71.85", "METRO FUEL", "Transport & Fuel"),
    (12, "PIXEL CINEMAS", "96.00", "PIXEL", "Fun & Entertainment"),
    (9, "PAPERBARK HOME STORE", "221.90", "PAPERBARK", "Shopping"),
]

# Screens that also need the barber the mockups show (taught to the app for "categories").
NEEDS_BARBER = {"transaction-edit", "categories"}

# Screens that show the Insights page: the history plus an interest charge (date, text, amount).
NEEDS_FEES = {"insights", "insights-phone"}
INTEREST_CHARGE = ("2026-11-26", "INTEREST CHARGED", "42.18")
RECURRING_CATEGORIES = {
    "HILLTOP MOBILE": "Bills & Utilities",
    "FITLIFE GYM": "Health & Personal Care",
    "DAILY NEWS DIGITAL": "Subscriptions",
    "BRIGHTBOOKS ONLINE": "Subscriptions",
    "TUNEWAVE MUSIC": "Subscriptions",
    "CLOUDVAULT STORAGE": "Subscriptions",
}

# Screens still to build: mockup name -> the feature that delivers it.
PENDING: dict[str, str] = {}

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


def _no_app_factory(**_: object) -> TestClient:
    raise RuntimeError("Seeding never restarts the app")


def _seed(live_app: FastAPI, tmp_path: Path) -> DesignStatements:
    """Import the mockups' fictional history into the app the browser is about to open."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    return Builders(site, directory).seed_design_dataset()


def _set_design_budgets(site: Site) -> None:
    """The three budgets the mockups show (T023), so the budget fields, bars and columns appear."""
    for category, amount in DESIGN_BUDGETS.items():
        site.set_budget(category, amount)


def _seed_with_barber(live_app: FastAPI, tmp_path: Path, *, teach: bool) -> None:
    """The history, plus the barber the mockup shows. With ``teach`` the user has also taught two
    merchants, so the rules list has "Yours" rows."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    builders = Builders(site, directory)
    builders.seed_design_dataset()
    builders.import_rows([("2026-11-25", "CLIPPERS BARBER CO", "18.00")])
    if teach:
        barber = site.transactions(search="CLIPPERS BARBER")[0]
        site.edit_transaction(barber, category="Health & Personal Care")
        bakery = site.transactions(search="CORNER BAKERY")[0]
        site.edit_transaction(bakery, category="Eating Out & Takeaway")
        _set_design_budgets(site)


def _seed_flags(live_app: FastAPI, tmp_path: Path) -> None:
    """The history, plus payments no rule can categorise, so the Review page has cards."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    builders = Builders(site, directory)
    builders.seed_design_dataset()
    builders.import_rows(FLAGGED_PAYMENTS)


def _seed_fees(live_app: FastAPI, tmp_path: Path) -> None:
    """The history, plus an interest charge in November and six monthly payments, so the
    Insights page has a recommendation and its recurring and price rise cards have rows."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    builders = Builders(site, directory)
    builders.seed_design_dataset()
    builders.import_rows([INTEREST_CHARGE])
    builders.import_rows(_recurring_payments(), teach=RECURRING_CATEGORIES)
    builders.import_rows(
        [(f"2026-11-{day:02d}", text, amount) for day, text, amount, _, _ in BUDGETED_NOVEMBER],
        teach={keyword: category for _, _, _, keyword, category in BUDGETED_NOVEMBER},
    )
    _set_design_budgets(site)


def _recurring_payments() -> list[tuple[str, str, str]]:
    """Six payments billed every month from May to November 2026; two went up in price."""
    prices = {
        "HILLTOP MOBILE": [("65.00", 7)] * 7,
        "FITLIFE GYM": [("54.90", 5)] * 3 + [("59.90", 5)] * 4,
        "DAILY NEWS DIGITAL": [("28.00", 21)] * 7,
        "BRIGHTBOOKS ONLINE": [("16.99", 8)] * 6 + [("18.99", 8)],
        "TUNEWAVE MUSIC": [("13.99", 12)] * 7,
        "CLOUDVAULT STORAGE": [("4.49", 15)] * 7,
    }
    return [
        (f"2026-{month:02d}-{day:02d}", merchant, amount)
        for merchant, series in prices.items()
        for month, (amount, day) in zip(range(5, 12), series, strict=True)
    ]


def _seed_busy_month(live_app: FastAPI, tmp_path: Path) -> None:
    """The history, plus November purchases in several categories (taught to the app), a repayment
    and a refund, so the dashboard's charts and cards have something to show."""
    site = Site(TestClient(live_app), _no_app_factory, FakeClock(), tmp_path / "data")
    directory = tmp_path / "seed"
    directory.mkdir()
    builders = Builders(site, directory)
    builders.seed_design_dataset()
    rows = [(f"2026-11-{day:02d}", text, amount) for day, text, amount, _, _ in BUSY_NOVEMBER]
    rows.append(("2026-11-15", "PAYMENT - THANK YOU", "-2000.00"))
    builders.import_rows(
        rows, teach={keyword: category for _, _, _, keyword, category in BUSY_NOVEMBER}
    )
    _set_design_budgets(site)


def _drive_edit_screen(page: Page) -> None:
    """Open the drawer of the barber's transaction and pick a category, so the offer shows."""
    page.goto("/transactions?month=2026-11")
    page.get_by_role("row").filter(has_text="CLIPPERS BARBER CO").get_by_role(
        "link", name="Edit transaction"
    ).click()
    dialog = page.get_by_role("dialog")
    dialog.wait_for()
    dialog.get_by_label("Category").select_option(label="Health & Personal Care")
    page.get_by_text("Was: Other").wait_for()


def _choose_and_read(page: Page, files: list[Path]) -> None:
    page.locator("input[type=file]").set_input_files(files)
    page.get_by_role("button", name="Read statements").click()


def _drive_import_screen(name: str, page: Page, seeded: DesignStatements) -> None:
    """Leave the browser on the import screen ``name``, reached by using the pages."""
    log_in_existing(page)
    page.goto("/import")
    if name == "import-upload":
        page.locator("input[type=file]").set_input_files(seeded.new_statements)
        page.get_by_text("2 files selected").wait_for()
    elif name == "import-error":
        _choose_and_read(page, [seeded.scanned])
        page.get_by_role("alert").wait_for()
    else:
        _choose_and_read(page, seeded.new_statements)
        page.wait_for_url("**/import/preview/**")
        if name == "import-done":
            page.get_by_role("button", name=re.compile(r"^Import \d+ transactions$")).click()
            page.wait_for_url("**/import/done/**")


@pytest.mark.screens
@pytest.mark.browser
@pytest.mark.parametrize("name", SCREENS)
def test_screen(name: str, page: Page, live_app: FastAPI, tmp_path: Path) -> None:
    width = PHONE_WIDTH if name.endswith("-phone") else DESKTOP_WIDTH
    page.set_viewport_size({"width": width, "height": VIEWPORT_HEIGHT})
    if name == "login":
        _fail_a_login(page)  # leaves the page on /login with the error showing
    elif name in NEEDS_SEED:
        _drive_import_screen(name, page, _seed(live_app, tmp_path))
    elif name in NEEDS_BARBER:
        _seed_with_barber(live_app, tmp_path, teach=name == "categories")
        log_in_existing(page)
        if name == "transaction-edit":
            _drive_edit_screen(page)
        else:
            page.goto(DELIVERED[name])
    elif name in NEEDS_FLAGS:
        _seed_flags(live_app, tmp_path)
        log_in_existing(page)
        page.goto(DELIVERED[name])
    elif name in NEEDS_FEES:
        _seed_fees(live_app, tmp_path)
        log_in_existing(page)
        page.goto(DELIVERED[name])
    elif name in NEEDS_BUSY_MONTH:
        _seed_busy_month(live_app, tmp_path)
        log_in_existing(page)
        page.goto(DELIVERED[name])
    elif name in NEEDS_HISTORY:
        _seed(live_app, tmp_path)
        log_in_existing(page)
        page.goto(DELIVERED[name])
    else:
        if name in NEEDS_LOGIN:
            log_in(page)
        page.goto(DELIVERED[name])
    if name == "import-preview":
        # The mockup shows a skipped duplicate: the block and its pill must be on the screen.
        expect(page.get_by_text("Duplicates skipped")).to_be_visible()
        expect(page.get_by_text("1 duplicate", exact=True)).to_be_visible()
        # The sticky action bar sits at the foot of the viewport: grow the viewport to the page
        # so it ends the page, as in the mockup.
        height = page.evaluate("document.documentElement.scrollHeight")
        page.set_viewport_size({"width": width, "height": height})
    if name.startswith(("dashboard", "reporting")) and name != "dashboard-empty":
        # The charts must be drawn before the shot, not still showing their skeletons.
        page.wait_for_selector("[data-chart-ready]")
        expect(page.locator("[data-chart]:not([data-chart-ready])")).to_have_count(0)
    if name.startswith("reporting"):
        # Changes in regular spending shows both of its lists, not the empty message.
        expect(page.get_by_test_id("mover-up-row").first).to_be_visible()
        expect(page.get_by_test_id("mover-down-row").first).to_be_visible()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=OUTPUT_DIR / f"{name}.png", full_page=True, animations="disabled")
