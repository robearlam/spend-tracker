"""Static checks of the Proxmox installer scripts (ADR-010); they need no container."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CT = "ct/spend-tracker.sh"
INSTALL = "install/spend-tracker-install.sh"
BEGIN = "# BEGIN spend-tracker repository override"
END = "# END spend-tracker repository override"
REPOSITORY = "https://github.com/robearlam/spend-tracker"
RAW = "https://raw.githubusercontent.com/robearlam/spend-tracker/main"


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _lines(name: str) -> list[str]:
    return [line.strip() for line in _text(name).splitlines()]


def _code(name: str) -> str:
    """The script without its comment lines."""
    return "\n".join(line for line in _lines(name) if not line.startswith("#"))


def _block() -> str:
    return _text(CT).partition(BEGIN)[2].partition(END)[0]


@pytest.mark.parametrize(
    ("name", "default"),
    [
        ("tags", "finance"),
        ("cpu", "2"),
        ("ram", "2048"),
        ("disk", "6"),
        ("os", "debian"),
        ("version", "13"),
        ("arm64", "no"),
        ("unprivileged", "1"),
    ],
)
def test_container_default(name: str, default: str) -> None:
    assert f'var_{name}="${{var_{name}:-{default}}}"' in _lines(CT)


def test_names_keep_the_dash_after_the_shared_variables_call() -> None:
    lines = _lines(CT)
    start = lines.index("variables")
    assert lines.index('NSAPP="spend-tracker"') > start
    assert lines.index('var_install="${NSAPP}-install"') > start
    assert 'APP="Spend Tracker"' in lines


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_scripts_ask_no_questions_of_their_own(name: str) -> None:
    assert not re.search(r"\bwhiptail\b|\bread\s|prompt_", _code(name))


def test_override_sets_the_scripts_base_to_this_repository() -> None:
    block = _block()
    assert f'_st_scripts="{RAW}"' in block
    assert 'export COMMUNITY_SCRIPTS_URL="$_st_scripts"' in block
    assert "cs_confirm_source note" in block
    assert _text(CT).index(END) < _text(CT).index("\nstart\n")


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_the_shared_functions_are_not_redirected(name: str) -> None:
    assert not re.search(r"COMMUNITY_SCRIPTS_CORE_URL=", _code(name))
    assert not re.search(r"^(function )?curl ?\(\)", _code(name), re.MULTILINE)


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_scripts_send_no_statistics_of_their_own(name: str) -> None:
    assert not re.search(r"DIAGNOSTICS=|post_(to|update|progress)|telemetry", _code(name))


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_header_names_only_this_repository(name: str) -> None:
    header = dict(
        line.removeprefix("# ").split(": ", 1)
        for line in _lines(name)
        if line.startswith(("# Author: ", "# Source: "))
    )
    assert header == {"Author": "robearlam/spend-tracker", "Source": REPOSITORY}


def test_closing_url_uses_the_port() -> None:
    assert _lines(CT)[-1] == 'echo -e "${GATEWAY}${BGN}http://${IP}:7736${CL}"'


def test_install_script_names_the_port_only_for_the_service() -> None:
    with_port = [line for line in _lines(INSTALL) if "7736" in line]
    assert with_port == ["ExecStart=/usr/bin/spend-tracker serve --host 0.0.0.0 --port 7736"]
    assert ":7736" not in _text(INSTALL)


def test_install_uses_the_fixed_paths() -> None:
    script = _text(INSTALL)
    assert "cd /opt/spend-tracker" in script
    assert "install -d -o spend-tracker -g spend-tracker -m 0750 /var/lib/spend-tracker" in script
    assert "export SPEND_TRACKER_DATA_DIR=/var/lib/spend-tracker" in script


def test_install_builds_as_the_dockerfile_does() -> None:
    build = [line for line in _lines(INSTALL) if line.startswith("$STD uv ")]
    assert build[:3] == [
        "$STD uv sync --locked",
        "$STD uv run python scripts/build_assets.py",
        "$STD uv sync --locked --no-dev --no-editable",
    ]


def test_settings_file_is_written_only_if_absent() -> None:
    script = _text(INSTALL)
    guard = script.index("if [[ ! -f /etc/spend-tracker.env ]]; then")
    written = script.index(">/etc/spend-tracker.env")
    closed = script.index("\nfi\n", guard)
    assert guard < written < closed
    assert script.count(">/etc/spend-tracker.env") == 1


def test_settings_file_examples_are_real_settings() -> None:
    names = set(re.findall(r"^# (SPEND_TRACKER_[A-Z_]+)=", _text(INSTALL), re.MULTILINE))
    assert names == {"SPEND_TRACKER_SECURE_COOKIES"}
    assert "secure_cookies: bool" in _text("src/spend_tracker/config.py")


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_every_shellcheck_disable_gives_its_codes_and_reason(name: str) -> None:
    directives = [line for line in _lines(name) if "shellcheck disable" in line]
    assert directives
    for line in directives:
        assert re.fullmatch(r"# shellcheck disable=SC\d+(,SC\d+)* # \S.*", line), line
