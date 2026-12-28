"""Shared fixtures: the fakes, an app factory and a test client."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.db.engine import SessionFactory, make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.services.ports import Clock, PdfExtractor
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.fakes.pdf import FakePdfExtractor
from tests.support.builders import Builders
from tests.support.site import Site

pytest_plugins = ["tests.support.browser"]

AppFactory = Callable[..., TestClient]


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake_pdf() -> FakePdfExtractor:
    return FakePdfExtractor()


@pytest.fixture
def app_factory(tmp_path: Path) -> Iterator[AppFactory]:
    """Build the real app on a temp data dir; the factory's overrides are the shared fakes."""
    clients: list[TestClient] = []

    def build(
        *,
        clock: Clock | None = None,
        pdf_extractor: PdfExtractor | None = None,
        secure_cookies: bool = False,
        version: str | None = None,
    ) -> TestClient:
        settings = Settings(data_dir=tmp_path / "data", secure_cookies=secure_cookies)
        app = create_app(settings, clock=clock, pdf_extractor=pdf_extractor, version=version)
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
def db_session(tmp_path: Path) -> Iterator[Session]:
    """A session on a real SQLite file migrated to head (for service unit tests)."""
    engine = make_engine(tmp_path / "unit" / "test.db")
    upgrade_head(engine)
    with SessionFactory(engine)() as session:
        yield session
    engine.dispose()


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
    """Docker and installer tests run only when their variable is 1 (CI sets it)."""
    for marker, variable in (
        ("docker", "SPEND_TRACKER_DOCKER_TESTS"),
        ("installer", "SPEND_TRACKER_INSTALLER_TESTS"),
    ):
        if os.environ.get(variable) == "1":
            continue
        skip = pytest.mark.skip(reason=f"needs Docker: set {variable}=1")
        for item in items:
            if marker in item.keywords:
                item.add_marker(skip)
