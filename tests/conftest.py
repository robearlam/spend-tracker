"""Shared fixtures: the fakes, an app factory and a test client."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.services.ports import Clock
from tests.fakes.clock import FakeClock
from tests.support.builders import Builders
from tests.support.site import Site

pytest_plugins = ["tests.support.browser"]

AppFactory = Callable[..., TestClient]


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def app_factory(tmp_path: Path) -> Iterator[AppFactory]:
    """Build the real app on a temp data dir; the factory's overrides are the shared fakes."""
    clients: list[TestClient] = []

    def build(*, clock: Clock | None = None) -> TestClient:
        app = create_app(Settings(data_dir=tmp_path / "data"), clock=clock)
        client = TestClient(app)
        client.__enter__()  # runs the lifespan, so migrations are applied
        clients.append(client)
        return client

    yield build
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(app_factory: AppFactory, fake_clock: FakeClock) -> TestClient:
    return app_factory(clock=fake_clock)


@pytest.fixture
def site(
    client: TestClient, app_factory: AppFactory, fake_clock: FakeClock, tmp_path: Path
) -> Site:
    """A fresh install with a browser on it (no account yet): the acceptance-test driver."""
    return Site(client, app_factory, fake_clock, tmp_path / "data")


@pytest.fixture
def builders(site: Site, tmp_path: Path) -> Builders:
    """Seed data by really importing generated statements through ``site``."""
    directory = tmp_path / "seed"
    directory.mkdir()
    return Builders(site, directory)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Docker tests run only when SPEND_TRACKER_DOCKER_TESTS=1 (CI sets it)."""
    if os.environ.get("SPEND_TRACKER_DOCKER_TESTS") == "1":
        return
    skip_docker = pytest.mark.skip(reason="needs Docker: set SPEND_TRACKER_DOCKER_TESTS=1")
    for item in items:
        if "docker" in item.keywords:
            item.add_marker(skip_docker)
