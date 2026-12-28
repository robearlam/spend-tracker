"""Nothing that can show transactions or carry a token may be stored by a browser or a proxy."""

import pytest
from fastapi.testclient import TestClient
from httpx import Headers
from starlette.responses import Response

from spend_tracker.web.middleware import add_vary_cookie
from tests.support.html import form_value
from tests.support.site import Site

PAGES = [
    "/dashboard",
    "/transactions",
    "/transactions/hidden",
    "/review",
    "/insights",
    "/reporting",
    "/settings",
    "/settings/export.csv",
]


def _vary(headers: Headers) -> list[str]:
    value = headers.get("vary", "")
    return [part.strip() for part in value.split(",") if part.strip()]


@pytest.mark.parametrize("path", PAGES)
def test_logged_in_pages_and_the_export_are_not_stored(site: Site, path: str) -> None:
    site.start()
    response = site.client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "Cookie" in _vary(response.headers)


def test_an_htmx_fragment_is_not_stored(site: Site) -> None:
    site.start()
    response = site.client.get("/transactions", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "Cookie" in _vary(response.headers)


def test_redirects_are_not_stored(site: Site) -> None:
    site.start()
    response = site.get("/login")
    assert response.status_code == 303
    assert response.headers["cache-control"] == "no-store"
    assert "Cookie" in _vary(response.headers)


def test_the_login_and_setup_pages_are_not_stored(site: Site, client: TestClient) -> None:
    setup = client.get("/setup")
    assert setup.headers["cache-control"] == "no-store"
    assert "Cookie" in _vary(setup.headers)
    site.create_account()
    login = client.get("/login")
    assert login.headers["cache-control"] == "no-store"
    assert "Cookie" in _vary(login.headers)
    assert form_value(login.text, "csrf_token")


def test_an_error_page_is_not_stored(site: Site) -> None:
    site.start()
    response = site.client.get("/no-such-page")
    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/healthz", "/static/js/app.js"])
def test_health_and_static_files_stay_cacheable(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert "cache-control" not in response.headers
    assert "Cookie" not in _vary(response.headers)


@pytest.mark.parametrize(
    ("existing", "expected"),
    [
        (None, "Cookie"),
        ("Accept-Encoding", "Accept-Encoding, Cookie"),
        ("Accept-Encoding, Cookie", "Accept-Encoding, Cookie"),
        ("cookie", "cookie"),
    ],
)
def test_an_existing_vary_value_is_kept_and_cookie_added_once(
    existing: str | None, expected: str
) -> None:
    response = Response()
    if existing is not None:
        response.headers["Vary"] = existing

    add_vary_cookie(response)

    assert response.headers["vary"] == expected
