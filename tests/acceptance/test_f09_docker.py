"""PRD Feature 9: Docker deployment (runs only when SPEND_TRACKER_DOCKER_TESTS=1)."""

import httpx
import pytest

from tests.support.docker import compose_project

PENDING = "pending: F9 Docker deployment"


@pytest.mark.docker
@pytest.mark.skip(reason=PENDING)
def test_f09_compose_up_shows_the_create_account_page() -> None:
    """PRD F9: fresh host, `docker compose up -d` -> reachable on :8000, create-account page."""
    with compose_project() as compose:
        compose.up()
        response = httpx.get(f"{compose.base_url}/", follow_redirects=True)
        assert response.status_code == 200
        assert response.url.path == "/setup"


@pytest.mark.docker
@pytest.mark.skip(reason=PENDING)
def test_f09_data_survives_down_and_up() -> None:
    """PRD F9: `docker compose down && docker compose up -d` -> data intact."""
    with compose_project() as compose:
        compose.up()
        compose.create_account(username="owner", password="correct-horse-1234")  # noqa: S106
        secret_before = compose.exec("cat", "/data/secret_key")
        compose.down()
        compose.up()
        response = httpx.get(f"{compose.base_url}/", follow_redirects=True)
        assert response.url.path == "/login"  # the account is still there
        assert compose.exec("cat", "/data/secret_key") == secret_before


@pytest.mark.docker
@pytest.mark.skip(reason=PENDING)
def test_f09_app_does_not_run_as_root() -> None:
    """PRD F9: `docker compose exec app id -u` -> not 0."""
    with compose_project() as compose:
        compose.up()
        assert compose.exec("id", "-u") != "0"
