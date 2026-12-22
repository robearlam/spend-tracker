"""Static checks of the Proxmox installer scripts (ADR-010); they need no container."""

import re
from pathlib import Path

import pytest

from tests.support.markdown import section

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


def _build_lines(name: str) -> list[str]:
    prefixes = ("$STD uv ", "export UV_", "SETUPTOOLS_SCM_PRETEND_VERSION=", "export SETUPTOOLS_")
    return [line for line in _lines(name) if line.startswith(prefixes)]


def _update_script() -> str:
    return _code(CT).partition("function update_script() {")[2].partition("\n}\n")[0]


def test_update_builds_as_the_install_does() -> None:
    assert _build_lines(CT) == _build_lines(INSTALL)


def test_an_interrupted_update_is_restored_before_the_release_check() -> None:
    script = _update_script()
    found = script.index("if [[ -d /opt/spend-tracker.previous ]]; then")
    restored = script.index("if ! _st_restore; then")
    assert found < restored < script.index("check_for_gh_release ")


def test_the_restore_is_armed_while_the_program_is_being_replaced() -> None:
    script = _update_script()
    stopped = script.index("systemctl stop spend-tracker")
    armed = script.index("trap _st_restore_on_exit EXIT")
    moved = script.index("mv /opt/spend-tracker /opt/spend-tracker.previous")
    healthy = script.index("if ! _st_wait_healthy; then")
    disarmed = script.index("trap on_exit EXIT")
    assert stopped < armed < moved < healthy < disarmed


def test_update_checks_health_and_reports_both_failures() -> None:
    script = _code(CT)
    assert "http://127.0.0.1:7736/healthz" in script
    assert "SECONDS + 60" in script
    failure = "Update to v${_st_new} failed: v${_st_old}"
    assert f"{failure} has been restored and is running" in script
    assert f"{failure} could not be restarted" in script


def test_update_leaves_the_settings_file_alone() -> None:
    assert "/etc/spend-tracker.env" not in _text(CT)


def test_readme_proxmox_section_has_no_docker_headings() -> None:
    text = section(_text("README.md"), "Run on Proxmox")
    assert not re.search(r"^#+ (Back up|Upgrading)", text, re.MULTILINE)


@pytest.mark.parametrize("name", [CT, INSTALL])
def test_every_shellcheck_disable_gives_its_codes_and_reason(name: str) -> None:
    directives = [line for line in _lines(name) if "shellcheck disable" in line]
    assert directives
    for line in directives:
        assert re.fullmatch(r"# shellcheck disable=SC\d+(,SC\d+)* # \S.*", line), line
