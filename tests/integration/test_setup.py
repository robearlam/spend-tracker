"""First-run account creation over HTTP: the setup gate, the form, its errors."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from spend_tracker.db.models import Account, Category
from spend_tracker.domain.currencies import CURRENCIES, currency_label
from spend_tracker.services import auth
from tests.support.html import element_ids, form_value, labels, select_options, tag_attribute
from tests.support.site import PASSWORD, Site

SHORT = "short"  # a password under the 12-character minimum
OTHER = "a-different-password-1"  # a confirmation that does not match PASSWORD


def _app(client: TestClient) -> FastAPI:
    app = client.app
    assert isinstance(app, FastAPI)
    return app


def _account(client: TestClient) -> Account:
    with _app(client).state.session_factory() as session:
        account: Account = session.scalars(select(Account)).one()
    return account


def _count(client: TestClient, model: type[Account] | type[Category]) -> int:
    with _app(client).state.session_factory() as session:
        return int(session.scalar(select(func.count()).select_from(model)) or 0)


def _form(client: TestClient, **overrides: str) -> dict[str, str]:
    data = {
        "csrf_token": form_value(client.get("/setup").text, "csrf_token"),
        "username": "owner",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
        "currency": "AUD",
        "date_format": "DD/MM/YYYY",
        "date_format_set_by_user": "",
    }
    data.update(overrides)
    return data


# -- the gate ----------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/", "/dashboard", "/login", "/transactions", "/anything/else"])
def test_every_page_redirects_to_setup_on_a_fresh_install(site: Site, path: str) -> None:
    response = site.get(path)
    assert response.status_code == 303
    assert response.headers["location"] == "/setup"


def test_head_and_post_redirect_too(client: TestClient) -> None:
    assert client.head("/dashboard", follow_redirects=False).status_code == 303
    data = _form(client)
    response = client.post("/dashboard", data=data, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/setup")


def test_health_and_static_stay_open(client: TestClient) -> None:
    assert client.get("/healthz", follow_redirects=False).status_code == 200
    assert client.get("/static/js/app.js", follow_redirects=False).status_code == 200


def test_setup_is_404_once_the_account_exists(site: Site, client: TestClient) -> None:
    assert site.create_account().status_code == 303
    assert client.get("/setup").status_code == 404
    data = {"csrf_token": client.cookies["st_csrf"], "username": "other", "password": PASSWORD}
    assert client.post("/setup", data=data).status_code == 404


def test_a_second_submit_creates_nothing(site: Site, client: TestClient) -> None:
    data = _form(client)
    assert client.post("/setup", data=data, follow_redirects=False).status_code == 303
    assert client.post("/setup", data=data, follow_redirects=False).status_code == 404
    assert _account(client).username == "owner"


def test_success_redirects_to_login_and_the_dashboard_needs_it(
    site: Site, client: TestClient
) -> None:
    response = site.create_account()
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.get("/login", follow_redirects=False).status_code == 200
    assert client.get("/dashboard", follow_redirects=False).headers["location"] == "/login"
    site.login()
    assert client.get("/dashboard", follow_redirects=False).status_code == 200


# -- the form ----------------------------------------------------------------------------------


def test_the_form_has_the_labelled_fields_in_order(client: TestClient) -> None:
    html = client.get("/setup").text
    found = labels(html)
    assert list(found) == ["Username", "Password", "Confirm password", "Currency", "Date format"]
    assert set(found.values()) <= element_ids(html)
    assert found["Confirm password"] == "confirm_password"


def test_the_page_texts(client: TestClient) -> None:
    text = Site.text(client.get("/setup"))
    for expected in (
        "Create your account",
        "This is a one-time setup. Spend Tracker has a single account: yours.",
        "Your transactions stay on this server. Nothing is sent anywhere else.",
        "At least 12 characters",
        "Type the same password again",
        "Create account",
    ):
        assert expected in text


def test_currency_options_are_all_thirty_with_aud_selected(client: TestClient) -> None:
    options = select_options(client.get("/setup").text, "currency")
    assert [(value, label) for value, label, _ in options] == [
        (currency.code, currency_label(currency)) for currency in CURRENCIES
    ]
    assert len(options) == 30
    assert ("AUD", "AUD - Australian dollar", True) in options
    assert [value for value, _, selected in options if selected] == ["AUD"]


def test_date_format_options_preselect_the_default(client: TestClient) -> None:
    options = select_options(client.get("/setup").text, "date_format")
    assert [(value, selected) for value, _, selected in options] == [
        ("DD/MM/YYYY", True),
        ("MM/DD/YYYY", False),
        ("YYYY-MM-DD", False),
    ]


def test_each_currency_option_carries_its_suggested_date_format(client: TestClient) -> None:
    html = client.get("/setup").text
    assert 'value="USD" data-date-format="MM/DD/YYYY"' in html
    assert 'value="JPY" data-date-format="YYYY-MM-DD"' in html
    assert 'value="GBP" data-date-format="DD/MM/YYYY"' in html


def test_the_page_is_csp_clean(client: TestClient) -> None:
    html = client.get("/setup").text
    assert "style=" not in html
    assert "<script>" not in html
    assert "/static/js/app.js" in html
    assert tag_attribute(html, "form", "method") == "post"


# -- errors ------------------------------------------------------------------------------------


def test_a_short_password_is_refused_with_the_hint_and_status_400(client: TestClient) -> None:
    data = _form(client, password=SHORT, confirm_password=SHORT)
    response = client.post("/setup", data=data)
    assert response.status_code == 400
    assert "Password must be at least 12 characters" in Site.text(response)
    assert client.get("/setup").status_code == 200


def test_a_mismatched_confirmation_is_refused(client: TestClient) -> None:
    response = client.post("/setup", data=_form(client, confirm_password=OTHER))
    assert response.status_code == 400
    assert "Passwords don't match" in Site.text(response)
    assert client.get("/setup").status_code == 200


def test_the_password_input_carries_the_minimum_length(client: TestClient) -> None:
    html = client.get("/setup").text
    assert 'data-min-length="12"' in html
    assert "At least 12 characters" in Site.text(client.get("/setup"))


def test_an_over_long_password_is_refused_under_the_field(client: TestClient) -> None:
    long_password = "x" * 129
    data = _form(client, password=long_password, confirm_password=long_password)
    response = client.post("/setup", data=data)
    assert response.status_code == 400
    under_field = response.text.split('id="password-hint"')[1].split("</p>")[0]
    assert "Password must be at most 128 characters" in under_field
    assert _count(client, Account) == 0


def test_a_128_character_password_is_accepted(client: TestClient) -> None:
    long_password = "x" * 128
    data = _form(client, password=long_password, confirm_password=long_password)
    assert client.post("/setup", data=data, follow_redirects=False).status_code == 303


# -- two set-ups at once -----------------------------------------------------------------------


def test_two_simultaneous_setups_end_as_one_account_and_one_404(client: TestClient) -> None:
    app = _app(client)
    clients = [TestClient(app), TestClient(app)]
    forms = [_form(c, username=f"owner{n}") for n, c in enumerate(clients)]
    barrier = threading.Barrier(2)

    def post(index: int) -> int:
        barrier.wait()
        response = clients[index].post("/setup", data=forms[index], follow_redirects=False)
        return int(response.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(post, range(2)))

    assert sorted(statuses) == [303, 404]
    assert _count(client, Account) == 1
    assert _count(client, Category) == 13


def test_a_set_up_that_loses_to_another_process_is_a_404_not_a_500(
    site: Site, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = _form(client, username="owner")
    assert site.create_account(username="owner").status_code == 303
    # The account check cannot see the other process's account; the unique username does.
    monkeypatch.setattr(auth, "account_exists", lambda _session: False)

    response = client.post("/setup", data=data, follow_redirects=False)

    assert response.status_code == 404
    assert _count(client, Account) == 1
    assert _count(client, Category) == 13


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"username": " "}, "Username is required"),
        ({"username": "x" * 65}, "Username must be 64 characters or fewer"),
        ({"currency": "XXX"}, "Choose a currency"),
        ({"currency": ""}, "Choose a currency"),
        ({"date_format": "YY/MM/DD"}, "Choose a date format"),
    ],
)
def test_other_field_errors(client: TestClient, overrides: dict[str, str], message: str) -> None:
    response = client.post("/setup", data=_form(client, **overrides))
    assert response.status_code == 400
    assert message in Site.text(response)


def test_errors_are_red_hints_tied_to_their_field(client: TestClient) -> None:
    html = client.post("/setup", data=_form(client, confirm_password=OTHER)).text
    assert 'id="confirm_password-hint"' in html
    assert 'aria-describedby="confirm_password-hint"' in html
    assert 'aria-invalid="true"' in html
    assert "text-error" in html


def test_values_are_kept_and_passwords_are_never_echoed(client: TestClient) -> None:
    response = client.post(
        "/setup",
        data=_form(
            client,
            username="kept-name",
            currency="USD",
            date_format="YYYY-MM-DD",
            confirm_password=OTHER,
        ),
    )
    html = response.text
    assert form_value(html, "username") == "kept-name"
    assert [v for v, _, selected in select_options(html, "currency") if selected] == ["USD"]
    assert [v for v, _, selected in select_options(html, "date_format") if selected] == [
        "YYYY-MM-DD"
    ]
    assert PASSWORD not in html
    assert OTHER not in html
    assert form_value(html, "password") == ""
    assert form_value(html, "confirm_password") == ""


def test_a_username_with_markup_is_escaped(client: TestClient) -> None:
    response = client.post("/setup", data=_form(client, username="<b>x</b>", password=SHORT))
    assert "<b>x</b>" not in response.text
    assert "&lt;b&gt;x&lt;/b&gt;" in response.text


def test_the_form_still_has_a_working_token_after_an_error(client: TestClient) -> None:
    bad = client.post("/setup", data=_form(client, password=SHORT))
    token = form_value(bad.text, "csrf_token")
    data = _form(client, csrf_token=token)
    assert client.post("/setup", data=data, follow_redirects=False).status_code == 303


# -- what is stored ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("currency", "date_format", "flag", "expected"),
    [
        ("USD", "MM/DD/YYYY", "", False),
        ("USD", "YYYY-MM-DD", "", True),
        ("USD", "MM/DD/YYYY", "true", True),
        ("AUD", "DD/MM/YYYY", "", False),
    ],
)
def test_date_format_set_by_user_is_recorded(
    client: TestClient, currency: str, date_format: str, flag: str, expected: bool
) -> None:
    data = _form(client, currency=currency, date_format=date_format, date_format_set_by_user=flag)
    assert client.post("/setup", data=data, follow_redirects=False).status_code == 303
    account = _account(client)
    assert (account.currency, account.date_format) == (currency, date_format)
    assert account.date_format_set_by_user is expected


def test_neither_the_secret_nor_the_password_is_logged(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    secret = _app(client).state.secret_key
    with caplog.at_level(logging.DEBUG):
        client.get("/dashboard")
        data = _form(client, username="distinctive-name")
        assert client.post("/setup", data=data, follow_redirects=False).status_code == 303
    assert secret not in caplog.text
    assert PASSWORD not in caplog.text
    assert "distinctive-name" not in caplog.text
    assert "Account created" in caplog.text
