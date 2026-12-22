"""Driver for the Proxmox installer tests (ADR-010): a Debian 13 container with systemd.

The methods marked ``pending`` are implemented by the task that delivers what they drive (the
task names them), once it has read the community repository's shared functions. Until then they
raise ``NotImplementedError`` and the tests stay skipped. The contract in each docstring is fixed:
a delivering task may change how a method works, never what it does or returns.

The shipped scripts run unchanged. "Releases" are archives of the commit under test, served to the
container through a ``curl`` shim; the shim answers the release lookup and the tarball download
for ``robearlam/spend-tracker`` and passes every other request through.
"""

import re
import shlex
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

import httpx
from fastapi.testclient import TestClient

from tests.fakes.clock import FakeClock
from tests.support.html import visible_text
from tests.support.site import Site

SERVICE = "spend-tracker"
PROGRAM_DIR = "/opt/spend-tracker"
DATA_DIR = "/var/lib/spend-tracker"
ENV_FILE = "/etc/spend-tracker.env"
PROBE_TABLE = "installer_probe"


class Fault(StrEnum):
    """What is wrong with a published release."""

    DOWNLOAD_FAILS = "download-fails"  # the tarball cannot be downloaded
    BUILD_FAILS = "build-fails"  # downloads, but building it fails
    # Builds, and migrates the database (a new revision that creates PROBE_TABLE, committed)
    # before the service fails to start.
    START_FAILS = "start-fails"


@dataclass(frozen=True)
class RunResult:
    exit_code: int
    output: str  # stdout and stderr together, without colour codes


class Machine:
    """One container. ``base_url`` reaches the container's port 7736 from the test process."""

    base_url: str

    def __init__(self, base_url: str, container: str) -> None:
        self.base_url = base_url
        self.container = container

    # -- pending: the install task -----------------------------------------------------------

    def publish(self, version: str, *, fault: Fault | None = None) -> None:
        """Make ``version`` (such as ``v1.3.0``) the latest release."""
        raise NotImplementedError("Implemented by the task that delivers the install script")

    def install(self) -> RunResult:
        """Run the install script, with the shared functions loaded as ``build_container`` loads
        them and install statistics off. On success, returns once ``/healthz`` answers."""
        raise NotImplementedError("Implemented by the task that delivers the install script")

    def restart(self) -> None:
        """Restart the container; returns once ``/healthz`` answers again."""
        raise NotImplementedError("Implemented by the task that delivers the install script")

    # -- pending: the update task ------------------------------------------------------------

    def update(self) -> RunResult:
        """Run ``ct/spend-tracker.sh`` inside the container, without prompts, to update."""
        raise NotImplementedError("Implemented by the task that delivers updating")

    # -- implemented -------------------------------------------------------------------------

    def sh(self, command: str, *, input_text: str | None = None) -> RunResult:
        """Run a shell command in the container as root."""
        completed = subprocess.run(  # noqa: S603
            ["docker", "exec", "-i", self.container, "bash", "-lc", command],  # noqa: S607
            input=input_text or "",
            capture_output=True,
            text=True,
            check=False,
        )
        output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", completed.stdout + completed.stderr)
        return RunResult(completed.returncode, output)

    def output_of(self, command: str) -> str:
        """The stripped output of a command that must succeed."""
        result = self.sh(command)
        assert result.exit_code == 0, result.output
        return result.output.strip()

    def browser(self, directory: Path) -> Site:
        """A browser without JavaScript on the installed app, with its own cookies.

        ``Site.restart`` and ``Site.second_session`` do not work on it.
        """
        client = httpx.Client(base_url=self.base_url, follow_redirects=True, timeout=60)

        def no_app_factory(**_: object) -> TestClient:
            raise AssertionError("The installed app cannot be rebuilt in-process")

        return Site(cast("TestClient", client), no_app_factory, FakeClock(), directory)

    def footer_version(self) -> str:
        """The version a logged-out page shows, such as ``v1.3.0``."""
        page = httpx.get(f"{self.base_url}/", follow_redirects=True)
        match = re.search(r"Spend Tracker (v[0-9][0-9.]*[0-9])", visible_text(page.text))
        assert match, "No version on the page"
        return match.group(1)

    def database_has_table(self, name: str) -> bool:
        code = (
            "import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); "
            "query = 'select count(*) from sqlite_master where name = ?'; "
            "print(c.execute(query, sys.argv[2:]).fetchone()[0])"
        )
        python = f"{PROGRAM_DIR}/.venv/bin/python"
        arguments = shlex.join([f"{DATA_DIR}/spend-tracker.db", name])
        return self.output_of(f'{python} -c "{code}" {arguments}') != "0"


@contextmanager
def installer_machine() -> Iterator[Machine]:
    """A fresh ``debian:13`` container with systemd and nothing installed, removed afterwards."""
    raise NotImplementedError("Implemented by the task that delivers the install script")
    yield  # pragma: no cover
