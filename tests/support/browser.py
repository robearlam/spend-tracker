"""Browser fixtures (Playwright sync API) and the live server they drive.

Sandbox convention (ADR-003, D-050): when ``FACTORY_SANDBOX=1`` every test launches its own
Chromium with ``--single-process`` and uses exactly one context in it; both are closed after the
test. Otherwise one browser serves the whole session and each test gets a new context.
"""

import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from tests.fakes.clock import FakeClock
from tests.support.site import PASSWORD, USERNAME, AppFactory, Site

ROOT = Path(__file__).resolve().parents[2]
COMPILED_CSS = ROOT / "src" / "spend_tracker" / "web" / "static" / "css" / "app.css"
SANDBOX_ARGS = ["--single-process"]


def _in_sandbox() -> bool:
    return os.environ.get("FACTORY_SANDBOX") == "1"


@pytest.fixture(scope="session")
def built_assets() -> None:
    """Compile the CSS and copy the vendored JS when they are missing."""
    if COMPILED_CSS.exists():
        return
    script = ROOT / "scripts" / "build_assets.py"
    subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)  # noqa: S603


@pytest.fixture
def live_app(tmp_path: Path, built_assets: None) -> FastAPI:
    """The real app (real adapters, a temp data dir) that ``live_server`` serves. A test that
    needs data in it first wraps it in ``Site(TestClient(live_app), ...)``: same app, same files."""
    return create_app(Settings(data_dir=tmp_path / "data"))


@pytest.fixture
def live_server(live_app: FastAPI) -> Iterator[str]:
    """``live_app`` served by uvicorn on a free localhost port."""
    app = live_app
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("The live server did not start")
        time.sleep(0.02)  # polling a server thread's start-up, not waiting on the UI
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


@pytest.fixture
def live_site(
    live_server: str,
    live_app: FastAPI,
    app_factory: AppFactory,
    fake_clock: FakeClock,
    tmp_path: Path,
) -> Site:
    """The HTTP driver on the app the browser is looking at, for seeding it and checking it."""
    return Site(TestClient(live_app), app_factory, fake_clock, tmp_path / "data")


def create_account(page: Page, *, password: str = PASSWORD) -> None:
    """Create the account through the setup form, as a person would."""
    page.goto("/setup")
    page.get_by_label("Username").fill(USERNAME)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_label("Confirm password").fill(password)
    page.get_by_role("button", name="Create account").click()
    page.wait_for_url("**/login")


def log_in_existing(page: Page, *, password: str = PASSWORD) -> None:
    """Log in through the login form when the account already exists (for example seeded)."""
    page.goto("/login")
    page.get_by_label("Username").fill(USERNAME)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url("**/dashboard")


def log_in(page: Page, *, password: str = PASSWORD) -> None:
    """Create the account, then log in through the login form, as a person would."""
    create_account(page, password=password)
    log_in_existing(page, password=password)


@pytest.fixture(scope="session")
def _playwright() -> Iterator[Playwright]:
    with sync_playwright() as playwright:
        yield playwright


def _launch(playwright: Playwright, args: list[str]) -> Browser:
    """Launch Chromium. Where it is not installed, skip locally but fail in CI."""
    try:
        return playwright.chromium.launch(args=args)
    except PlaywrightError as error:
        if "Executable doesn't exist" in str(error) and not os.environ.get("CI"):
            pytest.skip("Chromium is not installed here: run `uv run playwright install chromium`")
        raise


@pytest.fixture(scope="session")
def _shared_browser(_playwright: Playwright) -> Iterator[Browser | None]:
    if _in_sandbox():
        yield None
        return
    browser = _launch(_playwright, [])
    try:
        yield browser
    finally:
        browser.close()


@pytest.fixture
def browser(_playwright: Playwright, _shared_browser: Browser | None) -> Iterator[Browser]:
    if _shared_browser is not None:
        yield _shared_browser
        return
    own = _launch(_playwright, SANDBOX_ARGS)
    try:
        yield own
    finally:
        own.close()


@pytest.fixture
def page(browser: Browser, live_server: str) -> Iterator[Page]:
    context = browser.new_context(base_url=live_server, color_scheme="light")
    try:
        yield context.new_page()
    finally:
        context.close()
