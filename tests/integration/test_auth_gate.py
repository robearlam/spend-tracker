"""The auth gate fails closed: every route needs a session unless it is on the public list."""

import re

from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from starlette.routing import Mount

from spend_tracker.web.dependencies import PUBLIC_PATHS
from tests.support.html import form_value
from tests.support.site import Site


def _app(client: TestClient) -> FastAPI:
    app = client.app
    assert isinstance(app, FastAPI)
    return app


def _protected_routes(client: TestClient) -> list[tuple[str, str]]:
    """Every (method, path) the app serves that is not on the public list. Routers that were
    included are walked through FastAPI's route contexts, so none is missed."""
    found: list[tuple[str, str]] = []
    for route in iter_route_contexts(_app(client).routes):
        if isinstance(route.original_route, APIRoute) and route.path not in PUBLIC_PATHS:
            assert route.path is not None
            found.extend((method, route.path) for method in sorted(route.methods or ()))
    return found


def test_the_walk_finds_the_known_routes(site: Site, client: TestClient) -> None:
    site.create_account()
    found = _protected_routes(client)
    assert ("GET", "/dashboard") in found
    assert ("GET", "/") in found
    assert ("POST", "/logout") in found


def test_every_unlisted_route_refuses_a_logged_out_visitor(site: Site, client: TestClient) -> None:
    site.create_account()
    token = form_value(client.get("/login").text, "csrf_token")  # a valid pre-login token
    for method, template in _protected_routes(client):
        # An ``{id:int}`` path only matches digits, so such a parameter is filled in with one.
        path = re.sub(r"\{\w+:int\}", "1", template)
        response = client.request(method, path, data={"csrf_token": token}, follow_redirects=False)
        assert response.status_code == 303, (method, template)
        assert response.headers["location"] == "/login", (method, template)


def test_a_router_added_later_is_protected_without_doing_anything(
    site: Site, client: TestClient
) -> None:
    site.create_account()

    @_app(client).get("/_test/later")
    def later() -> dict[str, str]:
        return {"ok": "yes"}

    assert site.get("/_test/later").headers["location"] == "/login"
    site.login()
    assert client.get("/_test/later").status_code == 200


def test_the_public_list_is_exactly_the_four_paths() -> None:
    assert set(PUBLIC_PATHS) == {"/healthz", "/setup", "/login", "/login/forgot"}


def test_public_pages_stay_reachable_logged_out(site: Site, client: TestClient) -> None:
    site.create_account()
    assert client.get("/healthz").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/setup").status_code == 404  # the account exists, so setup is gone


def test_static_is_a_mount_outside_the_gate(client: TestClient) -> None:
    mounts = [
        route
        for route in iter_route_contexts(_app(client).routes)
        if isinstance(route.original_route, Mount)
    ]
    assert [mount.path for mount in mounts] == ["/static"]


def test_a_logged_out_htmx_request_gets_a_client_side_redirect(
    site: Site, client: TestClient
) -> None:
    site.create_account()
    response = client.get("/dashboard", headers={"HX-Request": "true"}, follow_redirects=False)
    assert response.status_code == 200
    assert response.headers["hx-redirect"] == "/login"


def test_the_root_redirects_to_the_dashboard_once_logged_in(site: Site) -> None:
    site.start()
    response = site.get("/")
    assert (response.status_code, response.headers["location"]) == (303, "/dashboard")


def test_the_root_redirects_a_logged_out_visitor_to_login(site: Site) -> None:
    site.create_account()
    assert site.get("/").headers["location"] == "/login"


def test_without_an_account_everything_still_goes_to_setup(site: Site) -> None:
    for path in ("/", "/dashboard", "/login"):
        assert site.get(path).headers["location"] == "/setup"
