"""Static checks of the Docker files, README and notices; they need no Docker."""

import json
import re
import shlex
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest
import yaml

from tests.support.dockerignore import is_ignored, read_patterns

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
    assert [i.args for i in _named(runtime, "EXPOSE")] == ["7736"]
    assert any("SPEND_TRACKER_DATA_DIR=/data" in i.args for i in _named(runtime, "ENV"))
    cmd = _named(runtime, "CMD")
    assert len(cmd) == 1
    assert json.loads(cmd[0].args) == [
        "spend-tracker",
        "serve",
        "--host",
        "0.0.0.0",  # noqa: S104 - checking the container command, not binding
        "--port",
        "7736",
    ]


def test_dockerfile_pins_uv_and_derives_site_packages() -> None:
    instructions = _instructions(_text("Dockerfile"))
    copies = [i.args for i in instructions if i.name == "COPY"]
    assert any(re.search(r"--from=ghcr\.io/astral-sh/uv:\d+\.\d+\.\d+ ", c) for c in copies)
    for i in instructions:
        if i.name == "RUN":
            assert "python3.12" not in i.args


def test_dockerfile_takes_the_version_as_a_build_argument() -> None:
    """The build context has no git history, so the tag-derived version is passed in."""
    builder = _stages(_text("Dockerfile"))[0]
    names = [i.name for i in builder]
    args = [i.args for i in _named(builder, "ARG")]
    assert "APP_VERSION=0.0.0" in args
    envs = [i.args for i in _named(builder, "ENV")]
    assert any("SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION" in env for env in envs)
    assert names.index("ARG") < next(n for n, i in enumerate(builder) if "uv sync" in i.args)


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
    for path in (
        "static/css/app.css",
        "vendor/htmx.min.js",
        "vendor/chart.umd.min.js",
        "icons/favicon.svg",
        "icons/favicon.ico",
        "icons/apple-touch-icon.png",
    ):
        assert path in check


# --- .dockerignore ------------------------------------------------------------------------


def _dockerignore_patterns() -> list[str]:
    return read_patterns(_text(".dockerignore"))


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
        "src/spend_tracker/web/templates/base.html",
    ):
        assert not is_ignored(needed, patterns), needed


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
        "src/spend_tracker/__pycache__/app.cpython-312.pyc",
        "scripts/__pycache__/build_assets.cpython-312.pyc",
        "src/spend_tracker/local.db",
    ):
        assert is_ignored(excluded, patterns), excluded
    assert not is_ignored(".env.example", patterns)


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
    assert host_port == "${SPEND_TRACKER_PORT:-7736}"
    assert container_port == "7736"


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


def _release_tags() -> list[str]:
    workflow = cast("dict[str, object]", yaml.safe_load(_text(".github/workflows/release.yml")))
    jobs = cast("dict[str, dict[str, object]]", workflow["jobs"])
    for job in jobs.values():
        for step in cast("list[dict[str, object]]", job.get("steps", [])):
            if str(step.get("uses", "")).startswith("docker/build-push-action"):
                with_ = cast("dict[str, str]", step["with"])
                return [line.strip() for line in with_["tags"].splitlines() if line.strip()]
    raise AssertionError("release.yml has no docker/build-push-action step")


def test_compose_image_matches_release_tags() -> None:
    image = str(_app_service()["image"])
    repository = image.partition(":")[0]
    tags = _release_tags()
    assert len(tags) == 2
    version_tags = [t for t in tags if t.endswith(":${{ steps.bump.outputs.version }}")]
    latest_tags = [t for t in tags if t.endswith(":latest")]
    assert len(version_tags) == 1
    assert len(latest_tags) == 1
    assert version_tags[0].partition(":")[0] == repository
    assert latest_tags[0].partition(":")[0] == repository
    assert repository == "ghcr.io/robearlam/spend-tracker"
    lines = _text("docker-compose.yml").splitlines()
    image_index = next(n for n, line in enumerate(lines) if line.strip().startswith("image:"))
    block: list[str] = []
    for line in reversed(lines[:image_index]):
        if not line.strip().startswith("#"):
            break
        block.append(line)
    comment = " ".join(block)
    assert block
    assert ":X.Y.Z" in comment
    assert ":latest" in comment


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


_COMPOSE_SUBCOMMANDS = {
    "up",
    "down",
    "pull",
    "stop",
    "start",
    "restart",
    "exec",
    "run",
    "cp",
    "logs",
    "ps",
}
_VALUE_FLAGS = {"-p", "-f", "--project-name", "--file", "--profile", "--env-file"}
_SERVICE_VALUE_FLAGS = {"-u", "--user", "-e", "--env", "-w", "--workdir", "-v", "--volume"}
_SERVICE_VALUE_FLAGS |= {"--name", "-p", "--publish", "--entrypoint"}


def _compose_commands(markdown: str) -> list[list[str]]:
    """Every `docker compose ...` command inside fenced code blocks, split on `&&`."""
    commands: list[list[str]] = []
    in_block = False
    for line in markdown.splitlines():
        if line.strip().startswith("```"):
            in_block = not in_block
            continue
        if not in_block:
            continue
        for part in line.split("&&"):
            argv = shlex.split(part)
            if argv[:2] == ["docker", "compose"]:
                commands.append(argv)
    return commands


def _subcommand_and_args(argv: list[str]) -> tuple[str, list[str]]:
    rest = argv[2:]
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in _VALUE_FLAGS else 1
    return rest[i], rest[i + 1 :]


def _service_of(argv: list[str]) -> str | None:
    """The service a command names: the `exec`/`run` target, or the `cp` source service."""
    subcommand, args = _subcommand_and_args(argv)
    if subcommand in {"exec", "run"}:
        i = 0
        while i < len(args):
            if args[i].startswith("-"):
                i += 2 if args[i] in _SERVICE_VALUE_FLAGS else 1
                continue
            return args[i]
        return None
    if subcommand == "cp":
        for arg in args:
            if not arg.startswith("-") and ":" in arg and not arg.startswith((".", "/")):
                return arg.partition(":")[0]
    return None


@pytest.mark.parametrize(
    ("command", "service"),
    [
        ("docker compose exec app spend-tracker reset-password", "app"),
        ("docker compose run --rm -T app tar czf - -C /data .", "app"),
        ("docker compose exec -u app web python", "web"),
        ("docker compose cp app:/tmp/x.db ./x.db", "app"),
        ("docker compose cp ./x.db db:/tmp/x.db", "db"),
        ("docker compose -p demo exec app ls", "app"),
        ("docker compose up -d --build", None),
    ],
)
def test_service_of_reads_exec_run_and_cp_targets(command: str, service: str | None) -> None:
    assert _service_of(shlex.split(command)) == service


def test_compose_commands_finds_commands_in_code_blocks_only() -> None:
    markdown = "docker compose stop\n\n```\ndocker compose pull && docker compose up -d\nls\n```\n"
    assert _compose_commands(markdown) == [
        ["docker", "compose", "pull"],
        ["docker", "compose", "up", "-d"],
    ]


def test_readme_compose_commands_match_compose_file() -> None:
    readme = _text("README.md")
    services = set(cast("dict[str, object]", _compose()["services"]))
    commands = _compose_commands(readme)
    assert commands
    for argv in commands:
        subcommand, _ = _subcommand_and_args(argv)
        assert subcommand in _COMPOSE_SUBCOMMANDS, argv
        service = _service_of(argv)
        if subcommand in {"exec", "run"} or service is not None:
            assert service in services, argv
    configuration = _section(readme, "Configuration")
    documented = set(re.findall(r"^\| `(SPEND_TRACKER_[A-Z_]+)`", configuration, re.MULTILINE))
    compose_variables = set(re.findall(r"\$\{(SPEND_TRACKER_[A-Z_]+)", _text("docker-compose.yml")))
    assert documented == compose_variables
    upgrading = _section(readme, "Upgrading")
    assert set(re.findall(r"SPEND_TRACKER_[A-Z_]+", upgrading)) <= compose_variables


def test_readme_compose_check_detects_a_wrong_service() -> None:
    bad = "```\ndocker compose exec web ls\n```\n"
    (argv,) = _compose_commands(bad)
    assert _service_of(argv) not in set(cast("dict[str, object]", _compose()["services"]))


def test_readme_documents_operating_the_app() -> None:
    readme = _text("README.md")
    for heading in ("Run with Docker", "Back up", "Upgrading", "Forgotten password"):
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


def test_readme_uses_loopback_address() -> None:
    readme = _text("README.md")
    assert "http://127.0.0.1:7736" in readme
    assert "localhost:7736" not in readme


def test_readme_backup_stops_before_copying() -> None:
    backup = _section(_text("README.md"), "Back up")
    assert backup.index("docker compose stop") < backup.index("docker compose start")
    assert "running or stopped" not in backup
    assert "Connection.backup" in backup or ".backup(" in backup
    assert "CSV export" in backup
    assert "docker run" not in backup
    assert "/data/backup.db" not in _text("README.md")
    commands = _compose_commands(backup)
    assert len(commands) == 6
    online = " ".join(next(c for c in commands if "sqlite3" in " ".join(c)))
    assert "'/tmp/spend-tracker-backup.db'" in online
    copy_index = next(n for n, c in enumerate(commands) if _subcommand_and_args(c)[0] == "cp")
    remove_index = next(n for n, c in enumerate(commands) if c[-2:] == ["rm", c[-1]])
    assert commands[copy_index][3].startswith("app:/tmp/")
    assert commands[remove_index][-1].startswith("/tmp/")  # noqa: S108 - README text, not a file
    assert copy_index < remove_index


def test_readme_upgrading_covers_published_and_local_images() -> None:
    upgrade = _section(_text("README.md"), "Upgrading")
    assert "Back up first" in upgrade
    assert "docker compose pull && docker compose up -d" in upgrade
    assert "git pull" in upgrade
    assert "docker compose up -d --build" in upgrade
    assert "migrations run automatically" in upgrade
    assert "data in the" in upgrade
    assert "SPEND_TRACKER_VERSION=1.3.0" in upgrade
    assert "latest" in upgrade
    assert "Spend Tracker vX.Y.Z" in upgrade
    assert "Settings > About" in upgrade
    assert "(RELEASING.md)" in upgrade
    assert "(CHANGELOG.md)" in upgrade
    assert "docker login" not in upgrade
    assert "no image is published yet" not in _text("README.md")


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
