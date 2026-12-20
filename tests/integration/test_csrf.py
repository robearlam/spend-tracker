"""CSRF protection: signed double-submit cookie on every state-changing request (ADR-006)."""

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from spend_tracker.db.models import Account, Category
from spend_tracker.web.csrf import COOKIE_NAME, create_token
from tests.conftest import AppFactory
from tests.support.html import form_value, tag_attribute
from tests.support.site import Site

FORM = {
    "username": "owner",
    "password": "correct-horse-1234",
    "confirm_password": "correct-horse-1234",
    "currency": "AUD",
    "date_format": "DD/MM/YYYY",
}


def _app(client: TestClient) -> FastAPI:
    app = client.app
    assert isinstance(app, FastAPI)
    return app


def _secret(client: TestClient) -> str:
    secret: str = _app(client).state.secret_key
    return secret


def _row_counts(client: TestClient) -> tuple[int, int]:
    with _app(client).state.session_factory() as session:
        accounts = session.scalar(select(func.count()).select_from(Account))
        categories = session.scalar(select(func.count()).select_from(Category))
    return accounts, categories


def _page_token(client: TestClient) -> str:
    return form_value(client.get("/setup").text, "csrf_token")


def _post(client: TestClient, **extra: str) -> int:
    response = client.post("/setup", data={**FORM, **extra}, follow_redirects=False)
    return int(response.status_code)


def _assert_nothing_created(client: TestClient) -> None:
    assert _row_counts(client) == (0, 0)


def test_no_cookie_and_no_token_is_refused(client: TestClient) -> None:
    assert _post(client) == 403
    _assert_nothing_created(client)


def test_token_without_cookie_is_refused(client: TestClient) -> None:
    token = _page_token(client)
    client.cookies.clear()
    assert _post(client, csrf_token=token) == 403
    _assert_nothing_created(client)


def test_cookie_without_token_is_refused(client: TestClient) -> None:
    _page_token(client)
    assert _post(client) == 403
    _assert_nothing_created(client)


def test_a_token_that_differs_from_the_cookie_is_refused(client: TestClient) -> None:
    _page_token(client)
    other = create_token(_secret(client))
    assert _post(client, csrf_token=other) == 403
    _assert_nothing_created(client)


def test_a_tampered_signature_is_refused(client: TestClient) -> None:
    token = _page_token(client)
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    client.cookies.set(COOKIE_NAME, tampered)
    assert _post(client, csrf_token=tampered) == 403
    _assert_nothing_created(client)


def test_an_unsigned_value_is_refused(client: TestClient) -> None:
    client.cookies.set(COOKIE_NAME, "just-a-nonce")
    assert _post(client, csrf_token="just-a-nonce") == 403  # noqa: S106
    _assert_nothing_created(client)


def test_a_token_signed_with_another_secret_is_refused(client: TestClient) -> None:
    forged = create_token("some-other-secret")
    client.cookies.set(COOKIE_NAME, forged)
    assert _post(client, csrf_token=forged) == 403
    _assert_nothing_created(client)


def test_the_refusal_page_explains_itself(client: TestClient) -> None:
    response = client.post("/setup", data=FORM, follow_redirects=False)
    assert response.status_code == 403
    assert "Your session expired or the form was invalid" in response.text


def test_a_valid_form_token_passes(client: TestClient) -> None:
    token = _page_token(client)
    assert _post(client, csrf_token=token) == 303
    assert _row_counts(client) == (1, 13)


def test_a_valid_header_token_passes_without_a_form_field(client: TestClient) -> None:
    token = _page_token(client)
    response = client.post(
        "/setup", data=FORM, headers={"X-CSRF-Token": token}, follow_redirects=False
    )
    assert response.status_code == 303


def test_a_wrong_header_token_is_refused_even_with_a_good_form_field(client: TestClient) -> None:
    token = _page_token(client)
    response = client.post(
        "/setup",
        data={**FORM, "csrf_token": token},
        headers={"X-CSRF-Token": create_token(_secret(client))},
        follow_redirects=False,
    )
    assert response.status_code == 403


def test_a_multipart_form_token_passes(client: TestClient) -> None:
    token = _page_token(client)
    response = client.post(
        "/setup",
        files={name: (None, value) for name, value in {**FORM, "csrf_token": token}.items()},
        follow_redirects=False,
    )
    assert response.status_code == 303


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "POST"])
def test_every_unsafe_method_needs_a_token(site: Site, client: TestClient, method: str) -> None:
    site.create_account()
    app = _app(client)

    @app.api_route("/_test/echo", methods=["PUT", "PATCH", "DELETE", "POST"])
    def echo() -> dict[str, str]:
        return {"ok": "yes"}

    site.login()
    client.get("/dashboard")  # a page that carries a token
    assert client.request(method, "/_test/echo").status_code == 403
    assert client.request(method, "/_test/echo", data={"csrf_token": "wrong"}).status_code == 403


def test_unsafe_methods_pass_with_the_header_token(site: Site, client: TestClient) -> None:
    site.create_account()
    app = _app(client)

    @app.api_route("/_test/echo", methods=["PUT", "PATCH", "DELETE", "POST"])
    def echo() -> dict[str, str]:
        return {"ok": "yes"}

    site.login()
    token = tag_attribute(client.get("/dashboard").text, "body", "hx-headers")
    assert token is not None
    header = json.loads(token)["X-CSRF-Token"]
    for method in ("PUT", "PATCH", "DELETE", "POST"):
        response = client.request(method, "/_test/echo", headers={"X-CSRF-Token": header})
        assert response.status_code == 200
        assert client.request(method, "/_test/echo").status_code == 403


def test_get_writes_nothing_to_the_database(client: TestClient) -> None:
    assert client.get("/setup").status_code == 200
    client.head("/setup")
    assert _row_counts(client) == (0, 0)


def test_health_and_static_set_no_csrf_cookie(client: TestClient) -> None:
    for path in ("/healthz", "/static/js/app.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert COOKIE_NAME not in response.headers.get("set-cookie", "")


def test_the_cookie_is_http_only_lax_and_scoped_to_the_site(client: TestClient) -> None:
    cookie = client.get("/setup").headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE_NAME}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert "Secure" not in cookie


def test_the_cookie_is_secure_when_configured(app_factory: AppFactory) -> None:
    client = app_factory(secure_cookies=True)
    assert "Secure" in client.get("/setup").headers["set-cookie"]


def test_the_cookie_is_reused_not_reissued(client: TestClient) -> None:
    first = _page_token(client)
    response = client.get("/setup")
    assert "set-cookie" not in response.headers
    assert form_value(response.text, "csrf_token") == first


def test_the_body_carries_the_token_for_htmx(client: TestClient) -> None:
    response = client.get("/setup")
    attribute = tag_attribute(response.text, "body", "hx-headers")
    assert attribute is not None
    assert json.loads(attribute) == {"X-CSRF-Token": client.cookies[COOKIE_NAME]}
