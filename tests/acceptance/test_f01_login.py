"""PRD Feature 1: login, first-run account, currency and date format, passwords."""

import getpass
from datetime import timedelta

import pytest
from playwright.sync_api import Page

from spend_tracker.cli import main
from tests.fakes.clock import FakeClock
from tests.support.builders import Builders
from tests.support.site import NEW_PASSWORD, PASSWORD, USERNAME, Site

PENDING_AUTH = "pending: F1 login and first-run account"
PENDING_FORMAT = "pending: F1 currency and date format"
PENDING_PASSWORDS = "pending: F1 change and reset password"
LOCKED_OUT = "Too many failed attempts. Try again in 15 minutes."


def _answers(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    """Feed the password prompts of the CLI (the one allowed monkeypatch)."""
    queue = iter(answers)

    def fake_getpass(prompt: str = "", stream: object = None) -> str:
        return next(queue)

    monkeypatch.setattr(getpass, "getpass", fake_getpass)


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_logged_out_dashboard_redirects_to_login(site: Site) -> None:
    """PRD F1: Not logged in, visit /dashboard -> redirected to /login."""
    site.create_account()
    response = site.get("/dashboard")
    assert response.status_code in (302, 303)
    assert response.headers["location"] == "/login"


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_fresh_install_redirects_to_create_account_then_404(site: Site) -> None:
    """PRD F1: Fresh install, /dashboard -> create-account page; afterwards that URL is 404."""
    response = site.get("/dashboard")
    assert response.status_code in (302, 303)
    assert response.headers["location"] == "/setup"
    site.create_account()
    assert site.get("/setup").status_code == 404


@pytest.mark.skip(reason=PENDING_FORMAT)
def test_f01_gbp_amounts_are_shown_with_pound_sign(site: Site, builders: Builders) -> None:
    """PRD F1: currency GBP, import a purchase of 54.20 -> shown as £54.20 everywhere."""
    site.start(currency="GBP")
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20")])
    assert "£54.20" in site.visible_text("/dashboard?month=2026-11")
    assert "£54.20" in site.visible_text("/transactions?month=2026-11")


@pytest.mark.skip(reason=PENDING_FORMAT)
def test_f01_jpy_amounts_have_no_decimals(site: Site, builders: Builders) -> None:
    """PRD F1: currency JPY, import a purchase of 1500 -> shown as ¥1,500."""
    site.start(currency="JPY")
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "1500")])
    assert "¥1,500" in site.visible_text("/transactions?month=2026-11")


@pytest.mark.skip(reason=PENDING_FORMAT)
def test_f01_changing_currency_never_changes_amounts(site: Site, builders: Builders) -> None:
    """PRD F1: AUD to NZD in Settings -> a $54.20 purchase is still 54.20, shown as $54.20."""
    site.start(currency="AUD")
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20")])
    site.update_settings(currency="NZD")
    assert site.settings()["currency"] == "NZD"
    rows = site.transactions("2026-11")
    assert [row.amount for row in rows] == ["$54.20"]


@pytest.mark.browser
@pytest.mark.skip(reason=PENDING_FORMAT)
def test_f01_date_format_follows_currency_until_set_by_hand(page: Page) -> None:
    """PRD F1: USD -> MM/DD/YYYY; GBP -> DD/MM/YYYY; set YYYY-MM-DD by hand, then EUR -> stays."""
    page.goto("/setup")
    currency = page.get_by_label("Currency")
    date_format = page.get_by_label("Date format")
    currency.select_option("USD")
    assert date_format.input_value() == "MM/DD/YYYY"
    currency.select_option("GBP")
    assert date_format.input_value() == "DD/MM/YYYY"
    date_format.select_option("YYYY-MM-DD")
    currency.select_option("EUR")
    assert date_format.input_value() == "YYYY-MM-DD"


@pytest.mark.skip(reason=PENDING_FORMAT)
def test_f01_dates_are_shown_in_the_chosen_format(site: Site, builders: Builders) -> None:
    """PRD F1: MM/DD/YYYY shows 3 April 2026 as 04/03/2026; DD/MM/YYYY in Settings -> 03/04/2026."""
    site.start(currency="USD")
    assert site.settings()["date_format"] == "MM/DD/YYYY"
    builders.import_rows([("2026-04-03", "EXAMPLE CAFE HILLTON", "5.50")])
    assert [row.date for row in site.transactions("2026-04")] == ["04/03/2026"]
    site.update_settings(date_format="DD/MM/YYYY")
    assert [row.date for row in site.transactions("2026-04")] == ["03/04/2026"]


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_short_password_is_refused(site: Site) -> None:
    """PRD F1: password `short` -> not created, `Password must be at least 12 characters`."""
    response = site.create_account(password="short")  # noqa: S106
    assert "Password must be at least 12 characters" in site.text(response)
    assert site.get("/setup").status_code == 200


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_mismatched_confirmation_is_refused(site: Site) -> None:
    """PRD F1: mismatched confirmation -> account not created, `Passwords don't match`."""
    response = site.create_account(confirm="a-different-password-1")
    assert "Passwords don't match" in site.text(response)
    assert site.get("/setup").status_code == 200


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_correct_login_lands_on_dashboard(site: Site) -> None:
    """PRD F1: Log in with the correct username and password -> lands on the dashboard."""
    site.create_account()
    response = site.login(USERNAME, PASSWORD)
    assert response.status_code in (302, 303)
    assert response.headers["location"] == "/dashboard"
    assert site.get("/dashboard").status_code == 200


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_wrong_login_gives_one_message_for_both_fields(site: Site) -> None:
    """PRD F1: Wrong password -> `Invalid username or password`; no hint which was wrong."""
    site.create_account()
    wrong_password = site.login(USERNAME, "not-the-password-1")
    wrong_username = site.login("someone-else", PASSWORD)
    assert "Invalid username or password" in site.text(wrong_password)
    assert "Invalid username or password" in site.text(wrong_username)
    assert site.get("/dashboard").headers["location"] == "/login"


@pytest.mark.skip(reason=PENDING_AUTH)
def test_f01_five_failed_logins_lock_login_for_fifteen_minutes(
    site: Site, fake_clock: FakeClock
) -> None:
    """PRD F1: After 5 failed attempts within 15 minutes, attempts are refused for 15 minutes."""
    site.create_account()
    for _ in range(5):
        site.login(USERNAME, "not-the-password-1")
    refused = site.login(USERNAME, PASSWORD)
    assert LOCKED_OUT in site.text(refused)
    assert site.get("/dashboard").headers["location"] == "/login"
    fake_clock.advance(timedelta(minutes=15, seconds=1))
    allowed = site.login(USERNAME, PASSWORD)
    assert allowed.headers["location"] == "/dashboard"


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_change_password_needs_the_current_one(site: Site) -> None:
    """PRD F1: wrong current password -> `Current password is incorrect`; nothing changes."""
    site.start()
    response = site.change_password("not-the-password-1", NEW_PASSWORD)
    assert "Current password is incorrect" in site.text(response)
    site.logout()
    assert site.login(USERNAME, PASSWORD).headers["location"] == "/dashboard"


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_change_password_logs_out_other_sessions(site: Site) -> None:
    """PRD F1: right current password -> new works, old doesn't, another browser is logged out."""
    site.start()
    other = site.second_session()
    other.login(USERNAME, PASSWORD)
    assert other.get("/dashboard").status_code == 200
    site.change_password(PASSWORD, NEW_PASSWORD)
    assert site.get("/dashboard").status_code == 200  # the current session stays logged in
    assert other.get("/dashboard").headers["location"] == "/login"
    site.logout()
    assert "Invalid username or password" in site.text(site.login(USERNAME, PASSWORD))
    assert site.login(USERNAME, NEW_PASSWORD).headers["location"] == "/dashboard"


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_forgotten_password_help_page_shows_the_command(site: Site) -> None:
    """PRD F1: Login page -> `Forgot your password?` -> help page with the reset command."""
    site.create_account()
    assert site.link_target("/login", "Forgot your password?") == "/login/forgot"
    help_text = site.visible_text("/login/forgot")
    assert "docker compose exec app spend-tracker reset-password" in help_text


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_reset_password_command_sets_a_new_password(
    site: Site,
    builders: Builders,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PRD F1: `reset-password` -> new password works, transactions stay, lockout cleared."""
    site.start()
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20")])
    site.logout()
    for _ in range(5):
        site.login(USERNAME, "not-the-password-1")
    assert LOCKED_OUT in site.text(site.login(USERNAME, PASSWORD))

    monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", str(site.data_dir))
    _answers(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password"]) == 0

    assert site.login(USERNAME, NEW_PASSWORD).headers["location"] == "/dashboard"
    assert [row.amount for row in site.transactions("2026-11")] == ["$54.20"]


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_reset_password_refuses_mismatched_passwords(
    site: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PRD F1: mismatched passwords -> `Passwords don't match`; password unchanged."""
    site.create_account()
    monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", str(site.data_dir))
    _answers(monkeypatch, NEW_PASSWORD, "another-password-123")
    assert main(["reset-password"]) != 0
    captured = capsys.readouterr()
    assert "Passwords don't match" in captured.out + captured.err
    assert site.login(USERNAME, PASSWORD).headers["location"] == "/dashboard"


@pytest.mark.skip(reason=PENDING_PASSWORDS)
def test_f01_reset_password_refuses_short_passwords(
    site: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PRD F1: too-short password -> `Password must be at least 12 characters`; unchanged."""
    site.create_account()
    monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", str(site.data_dir))
    _answers(monkeypatch, "short", "short")
    assert main(["reset-password"]) != 0
    captured = capsys.readouterr()
    assert "Password must be at least 12 characters" in captured.out + captured.err
    assert site.login(USERNAME, PASSWORD).headers["location"] == "/dashboard"
