"""PRD 003: updating an installed app, with a database backup and a fallback (ADR-010).

Runs only when SPEND_TRACKER_INSTALLER_TESTS=1.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.support.builders import Builders, Row
from tests.support.installer import (
    DATA_DIR,
    ENV_FILE,
    PROBE_TABLE,
    Fault,
    Machine,
    installer_machine,
)
from tests.support.site import Site

PENDING = "pending: F11 Proxmox update"
ROWS: list[Row] = [
    ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
    ("2026-11-09", "EXAMPLE SUPERMARKET NORTHTOWN", "84.25"),
]
DATABASES = (
    f'for f in {DATA_DIR}/*; do head -c 15 "$f" | grep -q "SQLite format 3" && echo "$f"; done; '
    "true"
)


@contextmanager
def _installed_with_data(directory: Path) -> Iterator[tuple[Machine, Site]]:
    """v1.2.0 installed, an account created and two transactions imported."""
    with installer_machine() as machine:
        machine.publish("v1.2.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        site = machine.browser(directory)
        site.start()
        Builders(site, directory).import_rows(ROWS)
        yield machine, site


def _descriptions(site: Site) -> list[str]:
    return sorted(row.description for row in site.transactions())


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_update_installs_the_newer_release_and_keeps_data(tmp_path: Path) -> None:
    """PRD 003: v1.2.0 with transactions, v1.3.0 published, `update` -> v1.3.0, all present."""
    with _installed_with_data(tmp_path) as (machine, site):
        machine.output_of(f"echo '# kept-by-update' >> {ENV_FILE}")
        machine.publish("v1.3.0")
        result = machine.update()
        assert result.exit_code == 0, result.output
        assert machine.footer_version() == "v1.3.0"
        assert _descriptions(site) == sorted(description for _, description, _ in ROWS)
        machine.output_of(f"grep -q kept-by-update {ENV_FILE}")
        assert len(machine.output_of(DATABASES).splitlines()) == 2  # live, and one backup


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_update_on_the_latest_release_changes_nothing(tmp_path: Path) -> None:
    """PRD 003: run `update` again -> already the latest; the service is not restarted."""
    with _installed_with_data(tmp_path) as (machine, _site):
        started = "systemctl show -p ActiveEnterTimestampMonotonic --value spend-tracker"
        before = machine.output_of(started)
        result = machine.update()
        assert result.exit_code == 0, result.output
        assert "1.2.0" in result.output
        assert machine.output_of(started) == before
        assert len(machine.output_of(DATABASES).splitlines()) == 1


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_only_the_most_recent_backup_is_kept(tmp_path: Path) -> None:
    """PRD 003: only the most recent database backup is kept."""
    with _installed_with_data(tmp_path) as (machine, _site):
        for version in ("v1.3.0", "v1.4.0"):
            machine.publish(version)
            result = machine.update()
            assert result.exit_code == 0, result.output
        assert machine.footer_version() == "v1.4.0"
        assert len(machine.output_of(DATABASES).splitlines()) == 2


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_failed_build_leaves_the_old_version_running(tmp_path: Path) -> None:
    """PRD 003: the new release's build fails -> running on v1.2.0 with its data, error exit."""
    with _installed_with_data(tmp_path) as (machine, site):
        machine.publish("v1.3.0", fault=Fault.BUILD_FAILS)
        result = machine.update()
        assert result.exit_code != 0
        assert machine.footer_version() == "v1.2.0"
        assert len(_descriptions(site)) == 2


@pytest.mark.installer
@pytest.mark.skip(reason=PENDING)
def test_f11_release_that_fails_to_start_is_rolled_back(tmp_path: Path) -> None:
    """PRD 003: v1.3.0 migrates then fails to start -> v1.2.0 and its database are put back."""
    with _installed_with_data(tmp_path) as (machine, site):
        machine.publish("v1.3.0", fault=Fault.START_FAILS)
        result = machine.update()
        assert result.exit_code != 0
        assert "Update to v1.3.0 failed: v1.2.0 has been restored and is running" in result.output
        assert machine.footer_version() == "v1.2.0"
        assert not machine.database_has_table(PROBE_TABLE)
        assert len(_descriptions(site)) == 2
        # The next good release still installs after a rollback.
        machine.publish("v1.3.1")
        retry = machine.update()
        assert retry.exit_code == 0, retry.output
        assert machine.footer_version() == "v1.3.1"
        assert len(_descriptions(site)) == 2
