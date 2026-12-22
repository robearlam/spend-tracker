"""PRD 003: port 7736 replaces 8000, and the private-repository notes are removed."""

import re
from pathlib import Path

import httpx
import pytest

from tests.support.docker import compose_project
from tests.support.markdown import section
from tests.support.server import free_port, served

ROOT = Path(__file__).resolve().parents[2]
PENDING_PORT = "pending: F9 default port 7736"
PENDING_NOTES = "pending: F9 private-repository notes removed"
OLD_PORT = re.compile(r"(?<!\d)8000(?!\d)")
TEXT_SUFFIXES = {".py", ".html", ".js", ".css", ".toml", ".ini", ".mako", ".sh", ".txt"}
BUILT_FOLDERS = {"vendor", "css", "__pycache__"}


@pytest.mark.skip(reason=PENDING_PORT)
def test_f09_serve_listens_on_7736_by_default(tmp_path: Path) -> None:
    """PRD 003: `uv run spend-tracker serve` -> the app is at `http://127.0.0.1:7736`."""
    with served(tmp_path, 7736) as base_url:
        response = httpx.get(f"{base_url}/", follow_redirects=True)
        assert response.status_code == 200
        assert response.url.path == "/setup"


@pytest.mark.skip(reason=PENDING_PORT)
def test_f09_serve_port_option_overrides_the_default(tmp_path: Path) -> None:
    """PRD 003: with `--port 9000`, the app is at that port (a free one is used here)."""
    port = free_port()
    with served(tmp_path, port, "--port", str(port)) as base_url:
        response = httpx.get(f"{base_url}/", follow_redirects=True)
        assert response.url.path == "/setup"


@pytest.mark.docker
@pytest.mark.skip(reason=PENDING_PORT)
def test_f09_compose_up_publishes_7736_by_default() -> None:
    """PRD 003: `docker compose up -d` -> create-account page on 7736; nothing on 8000."""
    with compose_project(default_port=True) as compose:
        compose.up()
        response = httpx.get("http://127.0.0.1:7736/", follow_redirects=True)
        assert response.url.path == "/setup"
        assert compose.published_ports() == {"7736/tcp": [("127.0.0.1", "7736")]}


@pytest.mark.docker
@pytest.mark.skip(reason=PENDING_PORT)
def test_f09_health_check_passes_on_7736_inside_the_container() -> None:
    """PRD 003: the image's health check passes with the app listening on 7736."""
    with compose_project() as compose:
        compose.up()
        probe = (
            "import urllib.request; "
            "print(urllib.request.urlopen('http://127.0.0.1:7736/healthz').status)"
        )
        assert compose.exec("python", "-c", probe) == "200"
        assert compose.wait_until_healthy() == "healthy"


def _shipped_files() -> list[Path]:
    files = [
        ROOT / name for name in ("Dockerfile", "docker-compose.yml", ".env.example", "README.md")
    ]
    for folder in ("src", "ct", "install"):
        files.extend(
            path
            for path in (ROOT / folder).rglob("*")
            if path.suffix in TEXT_SUFFIXES and not BUILT_FOLDERS & set(path.parts)
        )
    return files


@pytest.mark.skip(reason=PENDING_PORT)
def test_f09_no_use_of_port_8000_remains() -> None:
    """PRD 003: no 8000 in the Docker files, .env.example, README, src/, ct/ or install/."""
    stale = [
        str(path.relative_to(ROOT))
        for path in _shipped_files()
        if OLD_PORT.search(path.read_text(encoding="utf-8"))
    ]
    assert stale == []


@pytest.mark.skip(reason=PENDING_NOTES)
def test_f09_docs_no_longer_say_the_repository_is_private() -> None:
    """PRD 003: README and RELEASING.md no longer contain `docker login ghcr.io`."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    releasing = (ROOT / "RELEASING.md").read_text(encoding="utf-8")
    for text in (readme, releasing):
        assert "docker login" not in text
        assert "repository is private" not in text.lower()
        assert "private repositor" not in text.lower()
    assert "docker compose pull && docker compose up -d" in section(readme, "Upgrading")
