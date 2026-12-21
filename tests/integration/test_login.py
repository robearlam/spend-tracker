"""Login, logout, the session cookie, idle expiry, lockout across a restart, and the logs."""

import json
import logging
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from spend_tracker.db.models import LoginAttempt, UserSession
from spend_tracker.web.csrf import COOKIE_NAME as CSRF_COOKIE
from spend_tracker.web.csrf import create_token
from tests.conftest import AppFactory
from tests.fakes.clock import FakeClock
from tests.support.html import form_value, labels, link_href, tag_attribute
from tests.support.site import PASSWORD, USERNAME, Site

LOCKED_OUT = "Too many failed attempts. Try again in 15 minutes."
DAY = timedelta(days=1)


def _app(client: TestClient) -> FastAPI:
    app = client.app
    assert isinstance(app, FastAPI)
    return app


def _sessions(client: TestClient) -> list[UserSession]:
    with _app(client).state.session_factory() as session:
        return list(session.scalars(select(UserSession)))


def _set_cookie(site: Site) -> str:
    response = site.login()
    cookies = [c for c in response.headers.get_list("set-cookie") if c.startswith("st_session=")]
    assert len(cookies) == 1
    return cookies[0]


# -- the page --------------------------------------------------------------------------------


def test_the_login_page_texts_and_fields(site: Site, client: TestClient) -> None:
    site.create_account()
    html = client.get("/login").text
    text = Site.text(client.get("/login"))
    for expected in ("Log in", "Welcome back."):
        assert expected in text
    assert list(labels(html)) == ["Username", "Password"]
    assert tag_attribute(html, "form", "action") == "/login"
    assert "Forgot your password?" in text
    assert link_href(html, "Forgot your password?") == "/login/forgot"


def test_the_forgot_page_is_public_and_shows_both_commands(site: Site, client: TestClient) -> None:
    site.create_account()
    response = client.get("/login/forgot", follow_redirects=False)
    assert response.status_code == 200
    text = Site.text(response)
    assert "docker compose exec app spend-tracker reset-password" in text
    assert "spend-tracker reset-password" in text.replace(
        "docker compose exec app spend-tracker reset-password", ""
    )
    assert link_href(response.text, "Back to log in") == "/login"
    assert "style=" not in response.text
    assert "<script>" not in response.text


def test_a_logged_in_visitor_to_login_goes_to_the_dashboard(site: Site) -> None:
    site.start()
    response = site.get("/login")
    assert (response.status_code, response.headers["location"]) == (303, "/dashboard")


def test_success_redirects_with_the_cookie(site: Site) -> None:
    site.create_account()
    response = site.login()
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"
    assert "st_session=" in response.headers["set-cookie"]


def test_a_wrong_password_re_renders_with_400_and_keeps_only_the_username(site: Site) -> None:
    site.create_account()
    response = site.login(USERNAME, "not-the-password-1")
    assert response.status_code == 400
    assert "Invalid username or password" in site.text(response)
    assert 'role="alert"' in response.text
    assert form_value(response.text, "username") == USERNAME
    assert form_value(response.text, "password") == ""
    assert "not-the-password-1" not in response.text
    assert "st_session" not in response.headers.get("set-cookie", "")


def test_an_unknown_username_gives_the_same_message_and_status(site: Site) -> None:
    site.create_account()
    known = site.login(USERNAME, "not-the-password-1")
    unknown = site.login("nobody", "not-the-password-1")
    assert unknown.status_code == known.status_code == 400
    assert "Invalid username or password" in site.text(unknown)
    assert form_value(unknown.text, "username") == "nobody"


def test_an_over_long_password_is_refused_with_its_own_message_and_counts_as_an_attempt(
    site: Site, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    site.create_account()
    with caplog.at_level(logging.DEBUG):
        response = site.login("distinctive-user", "distinctive-" + "x" * 129)
    assert response.status_code == 400
    assert "Password must be at most 128 characters" in site.text(response)
    assert 'role="alert"' in response.text
    assert form_value(response.text, "password") == ""
    assert "st_session" not in response.headers.get("set-cookie", "")
    assert _attempts(client) == 1
    assert "distinctive-" not in caplog.text


def test_a_128_character_wrong_password_gets_the_usual_message(site: Site) -> None:
    site.create_account()
    response = site.login(USERNAME, "x" * 128)
    assert response.status_code == 400
    assert "Invalid username or password" in site.text(response)


def test_the_lockout_message_is_the_same_alert(site: Site) -> None:
    site.create_account()
    for _ in range(5):
        site.login(USERNAME, "not-the-password-1")
    response = site.login()
    assert response.status_code == 400
    assert LOCKED_OUT in site.text(response)
    assert 'role="alert"' in response.text
    assert form_value(response.text, "username") == USERNAME


def test_the_login_page_is_csp_clean(site: Site, client: TestClient) -> None:
    site.create_account()
    html = client.get("/login").text
    assert "style=" not in html
    assert "<script>" not in html


# -- the cookie ------------------------------------------------------------------------------


def test_the_session_cookie_flags(site: Site) -> None:
    site.create_account()
    cookie = _set_cookie(site)
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert f"Max-Age={30 * 24 * 60 * 60}" in cookie
    assert "Secure" not in cookie


def test_the_session_cookie_is_secure_when_configured(
    app_factory: AppFactory, fake_clock: FakeClock, site: Site
) -> None:
    secure_client = app_factory(clock=fake_clock, secure_cookies=True)
    secure_client.base_url = "https://testserver"  # secure cookies are only sent back over https
    secure = Site(secure_client, app_factory, fake_clock, site.data_dir)
    secure.create_account()
    assert "Secure" in _set_cookie(secure)


def test_the_database_holds_only_the_hash_of_the_token(site: Site, client: TestClient) -> None:
    site.start()
    token = client.cookies["st_session"]
    rows = _sessions(client)
    assert len(rows) == 1
    assert token not in (rows[0].token_hash, rows[0].csrf_secret)
    assert len(rows[0].token_hash) == 64


def test_the_cookie_is_reissued_when_last_seen_is_refreshed(
    site: Site, client: TestClient, fake_clock: FakeClock
) -> None:
    site.start()
    assert "set-cookie" not in site.get("/dashboard").headers
    fake_clock.advance(timedelta(seconds=61))
    refreshed = site.get("/dashboard")
    cookie = refreshed.headers["set-cookie"]
    assert cookie.startswith(f"st_session={client.cookies['st_session']}")
    assert f"Max-Age={30 * 24 * 60 * 60}" in cookie


# -- idle expiry and logout ------------------------------------------------------------------


def test_a_session_idle_for_thirty_days_and_a_second_is_refused(
    site: Site, client: TestClient, fake_clock: FakeClock
) -> None:
    site.start()
    fake_clock.advance(30 * DAY + timedelta(seconds=1))
    assert site.get("/dashboard").headers["location"] == "/login"
    assert _sessions(client) == []


def test_a_session_used_within_thirty_days_stays_valid(site: Site, fake_clock: FakeClock) -> None:
    site.start()
    for _ in range(3):
        fake_clock.advance(29 * DAY)
        assert site.get("/dashboard").status_code == 200


def test_logout_ends_the_session_and_the_old_cookie_no_longer_works(
    site: Site, client: TestClient
) -> None:
    site.start()
    old_cookie = client.cookies["st_session"]
    response = site.logout()
    assert (response.status_code, response.headers["location"]) == (303, "/login")
    assert "st_session=" in response.headers["set-cookie"]
    assert _sessions(client) == []
    client.cookies.set("st_session", old_cookie)
    assert site.get("/dashboard").headers["location"] == "/login"


def test_logout_needs_the_session_token(site: Site, client: TestClient) -> None:
    site.start()
    assert client.post("/logout", follow_redirects=False).status_code == 403
    assert len(_sessions(client)) == 1
    assert site.get("/dashboard").status_code == 200


def test_logout_refuses_the_pre_login_token(site: Site, client: TestClient) -> None:
    site.start()
    secret = _app(client).state.secret_key
    forged = create_token(secret)
    client.cookies.set(CSRF_COOKIE, forged)
    response = client.post("/logout", data={"csrf_token": forged}, follow_redirects=False)
    assert response.status_code == 403
    assert len(_sessions(client)) == 1


# -- CSRF inside a session -------------------------------------------------------------------


def test_the_logged_in_page_embeds_the_session_token(site: Site, client: TestClient) -> None:
    site.start()
    html = client.get("/dashboard").text
    token = form_value(html, "csrf_token")
    header = json.loads(tag_attribute(html, "body", "hx-headers") or "{}")
    assert header == {"X-CSRF-Token": token}
    assert token != client.cookies.get(CSRF_COOKIE)


def test_another_sessions_token_is_refused(site: Site, client: TestClient) -> None:
    site.start()
    other = site.second_session()
    other.login()
    other_token = form_value(other.client.get("/dashboard").text, "csrf_token")
    response = client.post("/logout", data={"csrf_token": other_token}, follow_redirects=False)
    assert response.status_code == 403
    assert len(_sessions(client)) == 2


def test_the_header_token_logs_out_too(site: Site, client: TestClient) -> None:
    site.start()
    token = form_value(client.get("/dashboard").text, "csrf_token")
    response = client.post("/logout", headers={"X-CSRF-Token": token}, follow_redirects=False)
    assert response.status_code == 303
    assert _sessions(client) == []


def test_the_pre_login_form_keeps_its_cookie_token(site: Site, client: TestClient) -> None:
    site.create_account()
    assert CSRF_COOKIE in client.cookies
    response = client.post(
        "/login",
        data={"username": USERNAME, "password": PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 403


# -- a stale login form posted while logged in -----------------------------------------------


def _attempts(client: TestClient) -> int:
    with _app(client).state.session_factory() as session:
        return len(session.scalars(select(LoginAttempt)).all())


def test_a_login_form_from_before_logging_in_is_harmless_afterwards(
    site: Site, client: TestClient
) -> None:
    site.create_account()
    stale_token = form_value(client.get("/login").text, "csrf_token")
    assert site.login().status_code == 303
    sessions_before = len(_sessions(client))

    response = client.post(
        "/login",
        data={"csrf_token": stale_token, "username": USERNAME, "password": "not-the-password-1"},
        follow_redirects=False,
    )

    assert (response.status_code, response.headers["location"]) == (303, "/dashboard")
    assert len(_sessions(client)) == sessions_before
    assert _attempts(client) == 0
    assert "st_session=" not in response.headers.get("set-cookie", "")


def test_a_forged_token_on_login_while_logged_in_is_still_refused(
    site: Site, client: TestClient
) -> None:
    site.start()
    forged = "forged." + "0" * 64
    client.cookies.set(CSRF_COOKIE, forged)

    response = client.post(
        "/login",
        data={"csrf_token": forged, "username": USERNAME, "password": PASSWORD},
        follow_redirects=False,
    )

    assert response.status_code == 403


def test_logging_in_clears_sessions_that_expired_unused(
    site: Site, client: TestClient, fake_clock: FakeClock
) -> None:
    site.start()
    other = site.second_session()
    other.login()
    assert len(_sessions(client)) == 2
    fake_clock.advance(31 * DAY)

    fresh = site.second_session()
    fresh.login()

    assert len(_sessions(client)) == 1


# -- the frame -------------------------------------------------------------------------------


def test_the_frame_shows_who_is_signed_in_with_logout_in_sidebar_and_drawer(
    site: Site, client: TestClient
) -> None:
    site.start()
    html = client.get("/dashboard").text
    assert Site.text(client.get("/dashboard")).count("Signed in as owner") == 2
    assert html.count('action="/logout"') == 2
    # The sidebar button is icon-only below lg (its aria-label names it); the drawer has one too.
    assert html.count('aria-label="Log out"') == 2
    assert "Spend Tracker v" in html
    assert 'hx-boost="false"' in html
    assert "style=" not in html
    assert "<script>" not in html


def test_the_frame_escapes_the_username(site: Site, client: TestClient) -> None:
    site.create_account(username="<i>x</i>")
    site.login("<i>x</i>")
    html = client.get("/dashboard").text
    assert "<i>x</i>" not in html
    assert "&lt;i&gt;x&lt;/i&gt;" in html


# -- lockout survives a restart --------------------------------------------------------------


def test_the_lock_survives_a_restart_and_a_locked_success_does_not_unlock(site: Site) -> None:
    site.create_account()
    for _ in range(5):
        site.login(USERNAME, "not-the-password-1")
    assert LOCKED_OUT in Site.text(site.login())
    restarted = site.restart()
    assert LOCKED_OUT in Site.text(restarted.login())
    assert restarted.get("/dashboard").headers["location"] == "/login"


def test_a_session_survives_a_restart(site: Site) -> None:
    site.start()
    restarted = site.restart()
    assert restarted.get("/dashboard").status_code == 200


# -- the logs --------------------------------------------------------------------------------


def test_a_failed_login_logs_no_credentials(
    site: Site, caplog: pytest.LogCaptureFixture, client: TestClient
) -> None:
    site.create_account()
    with caplog.at_level(logging.DEBUG):
        for _ in range(5):
            site.login("distinctive-user", "distinctive-pass-1")
        site.login(USERNAME, PASSWORD)  # refused while locked
    messages = [record.getMessage() for record in caplog.records]
    assert messages.count("Failed login attempt") == 5
    assert "distinctive-user" not in caplog.text
    assert "distinctive-pass-1" not in caplog.text
    assert PASSWORD not in caplog.text
    secret = _app(client).state.secret_key
    assert secret not in caplog.text


def test_a_successful_login_logs_no_token(
    site: Site, caplog: pytest.LogCaptureFixture, client: TestClient
) -> None:
    site.create_account()
    with caplog.at_level(logging.DEBUG):
        site.login()
    assert client.cookies["st_session"] not in caplog.text
