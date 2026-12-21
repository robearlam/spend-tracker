"""The Settings page: about, display preferences, change password and the log out button."""

from html import unescape

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select

from spend_tracker.db.models import Account, LoginAttempt, UserSession
from spend_tracker.version import get_version
from tests.support.builders import Builders
from tests.support.html import elements_with_testid, form_value, labels, link_href, select_options
from tests.support.site import NEW_PASSWORD, PASSWORD, USERNAME, Site

HEADINGS = ["About", "Display", "Export your data", "Change password", "Session"]


def _app(site: Site) -> FastAPI:
    app = site.client.app
    assert isinstance(app, FastAPI)
    return app


def _account(site: Site) -> Account:
    with _app(site).state.session_factory() as session:
        account: Account = session.scalars(select(Account)).one()
        return account


def _session_count(site: Site) -> int:
    with _app(site).state.session_factory() as session:
        return len(session.scalars(select(UserSession)).all())


def _page(site: Site, path: str = "/settings") -> str:
    response: Response = site.client.get(path)
    return response.text


# -- the page --------------------------------------------------------------------------------


def test_the_page_shows_every_card_in_order(site: Site) -> None:
    site.start()
    html = _page(site)
    text = Site.text(site.client.get("/settings"))
    positions = [text.index(heading) for heading in HEADINGS]
    assert positions == sorted(positions)
    assert "Settings" in text
    assert "<title>" in html


def test_the_password_card_takes_its_minimum_from_the_setting(site: Site) -> None:
    site.start()
    html = _page(site)
    text = Site.text(site.client.get("/settings"))
    assert 'data-min-length="12"' in html
    assert "Passwords need at least 12 characters." in text
    assert "At least 12 characters" in text


def test_an_over_long_new_password_is_refused_under_its_field(site: Site) -> None:
    site.start()
    before = _account(site).password_hash
    too_long = "x" * 129

    response = site.change_password(PASSWORD, too_long)

    assert response.status_code == 400
    under_field = response.text.split('id="new_password-hint"')[1].split("</p>")[0]
    assert "Password must be at most 128 characters" in under_field
    assert _account(site).password_hash == before


def test_the_settings_item_is_active_in_the_navigation(site: Site) -> None:
    site.start()
    html = _page(site)
    marker = 'aria-current="page"'
    start = html.index(marker)
    assert 'title="Settings"' in html[start : start + 400]


def test_about_shows_the_version_and_an_empty_database(site: Site) -> None:
    site.start()
    html = _page(site)
    [version] = elements_with_testid(html, "version")
    assert version.text == f"v{get_version()}"
    [database] = elements_with_testid(html, "database-summary")
    assert database.text == "No transactions yet"
    assert "See the README in the project repository" in Site.text(site.client.get("/settings"))


def test_about_summarises_the_stored_transactions_in_the_account_date_format(
    site: Site, builders: Builders
) -> None:
    site.start(currency="USD")
    builders.import_rows(
        [
            ("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20"),
            ("2026-11-28", "EXAMPLE CAFE HILLTON", "5.50"),
        ]
    )
    [database] = elements_with_testid(_page(site), "database-summary")
    assert database.text == "2 transactions · 11/03/2026 \u2013 11/28/2026"
    site.update_settings(date_format="YYYY-MM-DD")
    [database] = elements_with_testid(_page(site), "database-summary")
    assert database.text == "2 transactions · 2026-11-03 \u2013 2026-11-28"


def test_display_shows_the_stored_values_selected(site: Site) -> None:
    site.start(currency="GBP")
    html = _page(site)
    assert [v for v, _, selected in select_options(html, "currency") if selected] == ["GBP"]
    assert [v for v, _, selected in select_options(html, "date_format") if selected] == [
        "DD/MM/YYYY"
    ]
    assert len(select_options(html, "currency")) == 30
    assert form_value(html, "date_format_set_by_user") == ""


def test_the_forms_and_the_export_link(site: Site) -> None:
    site.start()
    html = _page(site)
    names = labels(html)
    for label in ("Currency", "Date format", "Current password", "New password"):
        assert label in names
    assert "Confirm new password" in names
    assert "At least 12 characters" in Site.text(site.client.get("/settings"))
    assert 'aria-disabled="true"' not in html
    assert link_href(html, "Export all transactions as CSV") == "/settings/export.csv"
    assert 'action="/settings/password"' in html
    assert "style=" not in html
    assert "<script>" not in html


def test_the_session_card_has_its_own_logout_form(site: Site) -> None:
    site.start()
    html = _page(site)
    assert html.count('action="/logout"') == 3  # sidebar, drawer and the Session card
    assert "30 days without use" in Site.text(site.client.get("/settings"))


# -- logged out and CSRF ---------------------------------------------------------------------


def test_logged_out_get_is_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/settings")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", ["/settings", "/settings/password"])
def test_logged_out_posts_are_sent_to_login(site: Site, path: str) -> None:
    site.create_account()
    token = form_value(site.client.get("/login").text, "csrf_token")
    posted = site.client.post(path, data={"csrf_token": token}, follow_redirects=False)
    assert (posted.status_code, posted.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", ["/settings", "/settings/password"])
def test_posts_without_a_csrf_token_are_refused(site: Site, path: str) -> None:
    site.start()
    response = site.client.post(
        path,
        data={"currency": "USD", "current_password": PASSWORD, "new_password": NEW_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 403
    assert _account(site).currency == "AUD"


# -- display ---------------------------------------------------------------------------------


def test_saving_display_redirects_and_shows_the_message(site: Site) -> None:
    site.start()
    response = site.update_settings(currency="NZD", date_format="YYYY-MM-DD")
    assert (response.status_code, response.headers["location"]) == (303, "/settings?saved=display")
    text = Site.text(site.client.get("/settings?saved=display"))
    assert "Settings saved" in text
    assert site.settings() == {"currency": "NZD", "date_format": "YYYY-MM-DD"}
    account = _account(site)
    assert (account.currency, account.date_format) == ("NZD", "YYYY-MM-DD")
    assert account.date_format_set_by_user is True


def test_a_prefilled_format_is_not_marked_as_chosen_by_hand(site: Site) -> None:
    site.start()
    site.update_settings(currency="USD", date_format="MM/DD/YYYY")
    assert _account(site).date_format_set_by_user is False


def test_a_hand_chosen_format_stays_chosen(site: Site) -> None:
    site.start()
    site.update_settings(date_format="YYYY-MM-DD")
    site.update_settings(currency="USD", date_format="MM/DD/YYYY")
    assert _account(site).date_format_set_by_user is True
    assert form_value(_page(site), "date_format_set_by_user") == "true"


@pytest.mark.parametrize(
    ("currency", "date_format", "message", "kept"),
    [
        ("XXX", "DD/MM/YYYY", "Choose a currency", ("XXX", "DD/MM/YYYY")),
        ("AUD", "YY-MM-DD", "Choose a date format", ("AUD", "YY-MM-DD")),
    ],
)
def test_invalid_display_values_give_400_and_change_nothing(
    site: Site, currency: str, date_format: str, message: str, kept: tuple[str, str]
) -> None:
    site.start()
    response = site.update_settings(currency=currency, date_format=date_format)
    assert response.status_code == 400
    assert message in Site.text(response)
    assert 'role="alert"' in response.text
    assert kept[0] in response.text or kept[1] in response.text
    account = _account(site)
    assert (account.currency, account.date_format) == ("AUD", "DD/MM/YYYY")


@pytest.mark.parametrize(
    "query", ["", "?saved=", "?saved=other", "?saved=<b>x</b>", "?saved=Display", "?saved=true"]
)
def test_other_saved_values_show_no_message(site: Site, query: str) -> None:
    site.start()
    response = site.client.get(f"/settings{query}")
    assert response.status_code == 200
    # The saved message is an alert (role="status" class=...); the page's empty toast region
    # (role="status" aria-live=...) is always there.
    assert 'role="status" class=' not in response.text
    assert "<b>x</b>" not in response.text


def test_the_password_message_shows_for_saved_password(site: Site) -> None:
    site.start()
    text = Site.text(site.client.get("/settings?saved=password"))
    assert "Password changed. Other sessions were logged out." in text


# -- change password -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("current", "new", "confirm", "message", "field"),
    [
        (
            "not-the-password-1",
            NEW_PASSWORD,
            NEW_PASSWORD,
            "Current password is incorrect",
            "current_password",
        ),
        (PASSWORD, "short", "short", "Password must be at least 12 characters", "new_password"),
        (
            PASSWORD,
            NEW_PASSWORD,
            "another-password-123",
            "Passwords don't match",
            "confirm_new_password",
        ),
    ],
)
def test_password_form_errors_show_under_the_right_field_and_change_nothing(
    site: Site, current: str, new: str, confirm: str, message: str, field: str
) -> None:
    site.start()
    before = _account(site).password_hash
    response = site.change_password(current, new, confirm)
    assert response.status_code == 400
    assert message in Site.text(response)
    assert f'id="{field}-hint"' in response.text
    under_field = response.text.split(f'id="{field}-hint"')[1].split("</p>")[0]
    assert message in unescape(under_field)
    for secret in (current, new, confirm):
        assert f'value="{secret}"' not in response.text
    assert _account(site).password_hash == before
    assert site.get("/dashboard").status_code == 200


def test_the_current_password_is_checked_before_the_new_one(site: Site) -> None:
    site.start()
    response = site.change_password("not-the-password-1", "short", "different-password-1")
    text = Site.text(response)
    assert "Current password is incorrect" in text
    assert "Password must be at least 12 characters" not in text


def test_a_wrong_current_password_does_not_count_toward_the_lockout(site: Site) -> None:
    site.start()
    for _ in range(6):
        site.change_password("not-the-password-1", NEW_PASSWORD)
    with _app(site).state.session_factory() as session:
        assert session.scalars(select(LoginAttempt)).all() == []
    site.logout()
    assert site.login().headers["location"] == "/dashboard"


def test_a_successful_change_keeps_this_session_and_ends_the_others(site: Site) -> None:
    site.start()
    other = site.second_session()
    other.login()
    assert _session_count(site) == 2
    response = site.change_password(PASSWORD, NEW_PASSWORD)
    assert (response.status_code, response.headers["location"]) == (
        303,
        "/settings?saved=password",
    )
    assert _session_count(site) == 1
    assert site.get("/settings").status_code == 200
    assert other.get("/dashboard").headers["location"] == "/login"
    site.logout()
    assert "Invalid username or password" in Site.text(site.login(USERNAME, PASSWORD))
    assert site.login(USERNAME, NEW_PASSWORD).headers["location"] == "/dashboard"


def test_the_page_after_a_change_keeps_working_for_the_cookie_session(
    site: Site, client: TestClient
) -> None:
    site.start()
    site.change_password(PASSWORD, NEW_PASSWORD)
    text = Site.text(client.get("/settings?saved=password"))
    assert "Password changed. Other sessions were logged out." in text
