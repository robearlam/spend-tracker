"""Static checks of the Docker files, README and notices; they need no Docker."""

import fnmatch
import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


# --- Dockerfile parsing -------------------------------------------------------------------


@dataclass(frozen=True)
class Instruction:
    name: str
    args: str


def _instructions(dockerfile: str) -> list[Instruction]:
    """Join backslash continuations, drop comments and blank lines."""
    logical: list[str] = []
    current = ""
    for raw in dockerfile.splitlines():
        stripped = raw.strip()
        if not current and (not stripped or stripped.startswith("#")):
            continue
        if current and stripped.startswith("#"):
            continue
        if stripped.endswith("\\"):
            current += stripped[:-1].strip() + " "
            continue
        logical.append((current + stripped).strip())
        current = ""
    if current:
        logical.append(current.strip())
    result: list[Instruction] = []
    for line in logical:
        name, _, args = line.partition(" ")
        result.append(Instruction(name.upper(), args.strip()))
    return result


def _stages(dockerfile: str) -> list[list[Instruction]]:
    stages: list[list[Instruction]] = []
    for instruction in _instructions(dockerfile):
        if instruction.name == "FROM":
            stages.append([])
        stages[-1].append(instruction)
    return stages


def _final_stage() -> list[Instruction]:
    return _stages(_text("Dockerfile"))[-1]


def _named(stage: list[Instruction], name: str) -> list[Instruction]:
    return [i for i in stage if i.name == name]


# --- Dockerfile ---------------------------------------------------------------------------


def test_dockerfile_runs_as_non_root_user() -> None:
    stages = _stages(_text("Dockerfile"))
    runtime = stages[-1]
    names = [i.name for i in runtime]
    users = _named(runtime, "USER")
    assert users
    assert users[-1].args == "app"
    assert names.index("USER") < names.index("CMD")
    assert any("useradd --uid 10001" in i.args for i in _named(runtime, "RUN"))
    for stage in stages:
        assert all(i.args.split()[0] != "root" for i in _named(stage, "USER"))


def test_dockerfile_has_healthcheck_volume_port_and_cmd() -> None:
    runtime = _final_stage()
    health = _named(runtime, "HEALTHCHECK")
    assert len(health) == 1
    assert "/healthz" in health[0].args
    assert [i.args for i in _named(runtime, "VOLUME")] == ["/data"]
    assert [i.args for i in _named(runtime, "EXPOSE")] == ["8000"]
    assert any("SPEND_TRACKER_DATA_DIR=/data" in i.args for i in _named(runtime, "ENV"))
    cmd = _named(runtime, "CMD")
    assert len(cmd) == 1
    assert json.loads(cmd[0].args) == [
        "spend-tracker",
        "serve",
        "--host",
        "0.0.0.0",  # noqa: S104 - checking the container command, not binding
        "--port",
        "8000",
    ]


def test_dockerfile_pins_uv_and_derives_site_packages() -> None:
    instructions = _instructions(_text("Dockerfile"))
    copies = [i.args for i in instructions if i.name == "COPY"]
    assert any(re.search(r"--from=ghcr\.io/astral-sh/uv:\d+\.\d+\.\d+ ", c) for c in copies)
    for i in instructions:
        if i.name == "RUN":
            assert "python3.12" not in i.args


def test_dockerfile_documents_how_to_pin_by_digest() -> None:
    dockerfile = _text("Dockerfile")
    assert "docker buildx imagetools inspect python:3.12-slim" in dockerfile
    assert "BOTH FROM lines" in dockerfile


def test_dockerfile_builds_assets_and_checks_vendored_js_in_image() -> None:
    builder = _stages(_text("Dockerfile"))[0]
    runs = [i.args for i in _named(builder, "RUN")]
    build_index = next(n for n, r in enumerate(runs) if "scripts/build_assets.py" in r)
    no_dev_index = next(n for n, r in enumerate(runs) if "uv sync --locked --no-dev" in r)
    check_index = next(n for n, r in enumerate(runs) if "htmx.min.js" in r)
    assert build_index < no_dev_index < check_index
    check = runs[check_index]
    for path in ("static/css/app.css", "vendor/htmx.min.js", "vendor/chart.umd.min.js"):
        assert path in check


# --- .dockerignore ------------------------------------------------------------------------


def _ignored(path: str, patterns: list[str]) -> bool:
    """Docker semantics: the last matching pattern wins, `!` negates, dirs cover contents."""
    ignored = False
    parts = path.split("/")
    prefixes = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    for pattern in patterns:
        negated = pattern.startswith("!")
        glob = pattern.lstrip("!").strip("/")
        if any(fnmatch.fnmatchcase(p, glob) for p in prefixes):
            ignored = not negated
    return ignored


def _dockerignore_patterns() -> list[str]:
    return [
        line.strip()
        for line in _text(".dockerignore").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def test_dockerignore_keeps_build_inputs_in_the_context() -> None:
    patterns = _dockerignore_patterns()
    for needed in (
        "pyproject.toml",
        "uv.lock",
        "README.md",
        ".python-version",
        "package.json",
        "package-lock.json",
        "frontend/app.css",
        "scripts/build_assets.py",
        "src/spend_tracker/cli.py",
    ):
        assert not _ignored(needed, patterns), needed


def test_dockerignore_excludes_tests_factory_data_and_secrets() -> None:
    patterns = _dockerignore_patterns()
    for excluded in (
        "tests/unit/test_docker_files.py",
        "factory/prd.md",
        "data/spend-tracker.db",
        ".git/HEAD",
        ".env",
        ".env.local",
        "spend-tracker.db",
    ):
        assert _ignored(excluded, patterns), excluded
    assert not _ignored(".env.example", patterns)


# --- Compose ------------------------------------------------------------------------------


def _compose() -> dict[str, object]:
    return cast("dict[str, object]", yaml.safe_load(_text("docker-compose.yml")))


def _app_service() -> dict[str, object]:
    services = cast("dict[str, dict[str, object]]", _compose()["services"])
    return services["app"]


def test_compose_publishes_only_on_loopback() -> None:
    ports = cast("list[str]", _app_service()["ports"])
    assert len(ports) == 1
    host_ip, _, rest = ports[0].partition(":")
    host_port, _, container_port = rest.rpartition(":")
    assert host_ip == "127.0.0.1"
    assert host_port == "${SPEND_TRACKER_PORT:-8000}"
    assert container_port == "8000"


def test_compose_hygiene() -> None:
    compose = _compose()
    app = _app_service()
    assert app["build"] == "."
    assert str(app["image"]).startswith("ghcr.io/robearlam/spend-tracker:")
    assert app["restart"] == "unless-stopped"
    assert app["volumes"] == ["spend-tracker-data:/data"]
    assert "spend-tracker-data" in cast("dict[str, object]", compose["volumes"])
    assert "privileged" not in app
    assert app.get("user") != "root"


def test_env_example_documents_every_compose_variable() -> None:
    compose_variables = set(re.findall(r"\$\{(SPEND_TRACKER_[A-Z_]+)", _text("docker-compose.yml")))
    example = _text(".env.example")
    assert compose_variables
    for name in compose_variables:
        assert f"{name}=" in example


# --- README -------------------------------------------------------------------------------


def _section(readme: str, heading: str) -> str:
    match = re.search(rf"^(#+) {re.escape(heading)}.*?$", readme, re.MULTILINE)
    assert match, heading
    level = len(match.group(1))
    rest = readme[match.end() :]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


def test_readme_documents_operating_the_app() -> None:
    readme = _text("README.md")
    for heading in ("Run with Docker", "Back up", "Upgrade", "Forgotten password"):
        assert re.search(rf"^#+ .*{heading}", readme, re.MULTILINE), heading
    assert "docker compose exec app spend-tracker reset-password" in readme


def test_readme_states_loopback_default_and_how_to_expose() -> None:
    readme = _text("README.md")
    run = _section(readme, "Run with Docker")
    assert "127.0.0.1" in run
    expose = _section(readme, "Expose it deliberately")
    assert "TLS" in expose
    assert "SPEND_TRACKER_SECURE_COOKIES=true" in expose
    assert "0.0.0.0" in expose  # noqa: S104 - checking README text, not binding


def test_readme_backup_stops_before_copying() -> None:
    backup = _section(_text("README.md"), "Back up")
    assert backup.index("docker compose stop") < backup.index("docker compose start")
    assert "running or stopped" not in backup
    assert "Connection.backup" in backup or ".backup(" in backup
    assert "CSV export" in backup


def test_readme_upgrade_matches_local_build() -> None:
    upgrade = _section(_text("README.md"), "Upgrade")
    assert "git pull" in upgrade
    assert "docker compose up -d --build" in upgrade
    assert "SPEND_TRACKER_VERSION" in upgrade
    assert "Back up first" in upgrade


# --- Third-party notices ------------------------------------------------------------------


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _runtime_packages() -> set[str]:
    lock = tomllib.loads(_text("uv.lock"))
    packages = {_norm(str(p["name"])): p for p in lock["package"]}
    root = packages["spend-tracker"]
    seen: set[str] = set()
    pending: list[tuple[str, tuple[str, ...]]] = [
        (_norm(str(d["name"])), tuple(d.get("extra", []))) for d in root["dependencies"]
    ]
    while pending:
        name, extras = pending.pop()
        package = packages[name]
        seen.add(name)
        entries = list(package.get("dependencies", []))
        optional = package.get("optional-dependencies", {})
        for extra in extras:
            entries.extend(optional.get(extra, []))
        for entry in entries:
            child = _norm(str(entry["name"]))
            if child not in seen:
                pending.append((child, tuple(entry.get("extra", []))))
    return seen


def test_notices_list_every_runtime_package() -> None:
    notices = _norm(_text("THIRD_PARTY_NOTICES.md"))
    runtime = _runtime_packages()
    assert {"uvicorn", "starlette", "pydantic", "pdfminer-six", "pypdfium2", "pyyaml"} <= runtime
    for name in sorted(runtime):
        assert f"| {name} |" in notices, name


def test_notices_state_the_jinja2_licence_exactly() -> None:
    line = next(
        row for row in _text("THIRD_PARTY_NOTICES.md").splitlines() if row.startswith("| Jinja2 |")
    )
    assert "BSD-3-Clause" in line
    assert "own dependencies carry their own licences" not in _text("THIRD_PARTY_NOTICES.md")
