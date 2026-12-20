"""Static checks of the Docker files and README; they need no Docker."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _final_stage(dockerfile: str) -> str:
    return dockerfile.split("\nFROM ")[-1]


def test_dockerfile_runs_as_non_root_user() -> None:
    dockerfile = _text("Dockerfile")
    runtime = _final_stage(dockerfile)
    assert re.search(r"^USER app$", runtime, re.MULTILINE)
    assert "useradd --uid 10001" in runtime
    assert "USER root" not in dockerfile


def test_dockerfile_has_healthcheck_volume_port_and_cmd() -> None:
    runtime = _final_stage(_text("Dockerfile"))
    assert re.search(r"^HEALTHCHECK ", runtime, re.MULTILINE)
    assert "/healthz" in runtime
    assert re.search(r"^VOLUME /data$", runtime, re.MULTILINE)
    assert re.search(r"^EXPOSE 8000$", runtime, re.MULTILINE)
    assert "SPEND_TRACKER_DATA_DIR=/data" in runtime
    assert ('CMD ["spend-tracker", "serve", "--host", "0.0.0.0", "--port", "8000"]') in runtime


def test_dockerfile_pins_uv_and_checks_assets() -> None:
    dockerfile = _text("Dockerfile")
    assert re.search(r"ghcr\.io/astral-sh/uv:\d+\.\d+\.\d+ ", dockerfile)
    assert "static/css/app.css" in dockerfile


def test_compose_maps_port_and_named_volume() -> None:
    compose = _text("docker-compose.yml")
    assert '"${SPEND_TRACKER_PORT:-8000}:8000"' in compose
    assert "- spend-tracker-data:/data" in compose
    assert re.search(r"^volumes:\n  spend-tracker-data:", compose, re.MULTILINE)
    assert "build: ." in compose
    assert "image: ghcr.io/robearlam/spend-tracker:" in compose
    assert "restart: unless-stopped" in compose
    assert "privileged" not in compose
    assert "user: root" not in compose


def test_dockerignore_excludes_tests_factory_and_data() -> None:
    lines = _text(".dockerignore").splitlines()
    for entry in ("tests", "factory", "data", ".git", ".env"):
        assert entry in lines


def test_env_example_documents_every_compose_variable() -> None:
    compose_variables = set(re.findall(r"\$\{(SPEND_TRACKER_[A-Z_]+)", _text("docker-compose.yml")))
    example = _text(".env.example")
    assert compose_variables
    for name in compose_variables:
        assert f"{name}=" in example


def test_readme_documents_operating_the_app() -> None:
    readme = _text("README.md")
    for heading in ("Run with Docker", "Back up", "Upgrade", "Forgotten password"):
        assert re.search(rf"^#+ .*{heading}", readme, re.MULTILINE), heading
    assert "docker compose exec app spend-tracker reset-password" in readme
