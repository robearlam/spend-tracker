"""PRD 003: the Proxmox installer, run in a clean Debian 13 container with systemd (ADR-010).

The container tests run only when SPEND_TRACKER_INSTALLER_TESTS=1. The host script's menu and
container creation need a real Proxmox server, which the factory does not have.
"""

from pathlib import Path

import httpx
import pytest

from tests.support.builders import Builders, Row
from tests.support.installer import DATA_DIR, PROGRAM_DIR, Fault, installer_machine
from tests.support.site import NEW_PASSWORD

ROOT = Path(__file__).resolve().parents[2]
PENDING = "pending: F11 Proxmox install"
ROWS: list[Row] = [
    ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
    ("2026-11-09", "EXAMPLE SUPERMARKET NORTHTOWN", "84.25"),
]
LATER_ROWS: list[Row] = [("2026-11-16", "EXAMPLE FUEL NORTHTOWN", "72.10")]


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_install_runs_the_app_as_a_service_without_root() -> None:
    """PRD 003: `systemctl is-active spend-tracker` -> active, not root, create-account page."""
    with installer_machine() as machine:
        machine.publish("v1.3.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        assert machine.output_of("systemctl is-active spend-tracker") == "active"
        assert machine.output_of("systemctl is-enabled spend-tracker") == "enabled"
        pid = machine.output_of("systemctl show -p MainPID --value spend-tracker")
        assert machine.output_of(f"awk '/^Uid:/ {{print $2}}' /proc/{pid}/status") != "0"
        response = httpx.get(f"{machine.base_url}/", follow_redirects=True)
        assert response.url.path == "/setup"


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_install_shows_the_release_version_and_keeps_data_apart(tmp_path: Path) -> None:
    """PRD 003: release v1.3.0 -> `Spend Tracker v1.3.0`; program and data apart; no Docker."""
    with installer_machine() as machine:
        machine.publish("v1.3.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        assert machine.footer_version() == "v1.3.0"
        machine.browser(tmp_path).start()
        machine.output_of(f"test -f {DATA_DIR}/spend-tracker.db")
        machine.output_of(f"test -f {DATA_DIR}/secret_key")
        machine.output_of(f"test -d {PROGRAM_DIR}")
        assert machine.sh(f"find {PROGRAM_DIR} -name '*.db' | grep .").exit_code != 0
        assert machine.sh("command -v docker").exit_code != 0


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_app_comes_back_with_its_data_after_a_restart(tmp_path: Path) -> None:
    """PRD 003: restart the container -> the app comes back at the same URL with its data."""
    with installer_machine() as machine:
        machine.publish("v1.3.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        site = machine.browser(tmp_path)
        site.start()
        Builders(site, tmp_path).import_rows(ROWS)
        machine.restart()
        assert len(site.transactions()) == 2


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_reset_password_command_works_as_root(tmp_path: Path) -> None:
    """PRD 003: `spend-tracker reset-password` -> new login works, data there, still writable."""
    with installer_machine() as machine:
        machine.publish("v1.3.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        site = machine.browser(tmp_path)
        site.start()
        builders = Builders(site, tmp_path)
        builders.import_rows(ROWS)
        reset = machine.sh(
            "spend-tracker reset-password", input_text=f"{NEW_PASSWORD}\n{NEW_PASSWORD}\n"
        )
        assert reset.exit_code == 0, reset.output
        assert site.login(password=NEW_PASSWORD).headers["location"] == "/dashboard"
        assert len(site.transactions()) == 2
        builders.import_rows(LATER_ROWS)
        assert len(site.transactions()) == 3


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_failed_install_stops_without_a_url() -> None:
    """PRD 003: the install step fails -> the script stops with an error, never prints a URL."""
    with installer_machine() as machine:
        machine.publish("v1.3.0", fault=Fault.DOWNLOAD_FAILS)
        result = machine.install()
        assert result.exit_code != 0
        assert ":7736" not in result.output
        assert machine.sh("systemctl is-active spend-tracker").exit_code != 0


@pytest.mark.skip(reason=PENDING)
def test_f11_repository_specific_code_is_one_marked_block() -> None:
    """PRD 003: deleting one marked block is the only change needed for the pull request."""
    script = (ROOT / "ct" / "spend-tracker.sh").read_text(encoding="utf-8")
    begin = "# BEGIN spend-tracker repository override"
    end = "# END spend-tracker repository override"
    assert script.count(begin) == 1
    assert script.count(end) == 1
    before, _, rest = script.partition(begin)
    block, _, after = rest.partition(end)
    assert "install/spend-tracker-install.sh" in block
    assert "robearlam/spend-tracker" in block
    assert "install/spend-tracker-install.sh" not in before + after
    assert ":7736" in before + after  # the closing URL survives without the block
    assert (ROOT / "install" / "spend-tracker-install.sh").is_file()
