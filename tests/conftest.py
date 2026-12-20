"""Shared fixtures: the fakes, an app factory and a test client."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.services.ports import Clock
from tests.fakes.clock import FakeClock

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
