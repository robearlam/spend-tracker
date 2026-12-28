"""The running version is per app, and ``?v=`` changes nothing about how a file is served."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from spend_tracker.version import get_version
from tests.conftest import AppFactory


def _version_of(client: TestClient) -> object:
    assert isinstance(client.app, FastAPI)
    return client.app.state.version


def test_the_app_runs_as_the_installed_version_unless_told_otherwise(
    app_factory: AppFactory,
) -> None:
    assert _version_of(app_factory()) == get_version()
    assert _version_of(app_factory(version="9.8.7")) == "9.8.7"


def test_the_footer_shows_the_running_version(app_factory: AppFactory) -> None:
    response = app_factory(version="9.8.7").get("/setup")

    assert "Spend Tracker v9.8.7" in response.text


def test_a_versioned_address_is_served_like_the_plain_one(app_factory: AppFactory) -> None:
    client = app_factory(version="9.8.7")

    plain = client.get("/static/js/app.js")
    versioned = client.get("/static/js/app.js?v=9.8.7")

    assert (plain.status_code, versioned.status_code) == (200, 200)
    assert versioned.content == plain.content
    for header in ("content-security-policy", "cache-control"):
        assert versioned.headers.get(header) == plain.headers.get(header)
