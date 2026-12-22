"""The installed service's upkeep (ADR-010): restart, settings file and update command.

Runs only when SPEND_TRACKER_INSTALLER_TESTS=1, like the other installer container tests.
"""

import pytest

from tests.support.installer import ENV_FILE, SCRIPTS_URL, installer_machine


@pytest.mark.installer
def test_f11_installed_service_restarts_and_keeps_to_this_repository() -> None:
    """A killed service comes back; the settings file is private; `update` runs our script."""
    with installer_machine() as machine:
        machine.publish("v1.3.0")
        result = machine.install()
        assert result.exit_code == 0, result.output
        machine.kill_service()
        assert machine.output_of("systemctl is-active spend-tracker") == "active"
        assert machine.output_of(f"stat -c '%U:%G %a' {ENV_FILE}") == "root:spend-tracker 640"
        update = machine.output_of("cat /usr/bin/update")
        assert f'export COMMUNITY_SCRIPTS_URL="{SCRIPTS_URL}"' in update
        assert 'export UPDATE_SCRIPT_NAME="spend-tracker"' in update
