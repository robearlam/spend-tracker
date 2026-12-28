"""Driver for the Proxmox installer tests (ADR-010): a Debian 13 container with systemd.

The contract in each method's docstring is fixed: a later task may change how a method works,
never what it does or returns.

The shipped scripts run unchanged. "Releases" are archives of the commit under test, served to the
container through a ``curl`` shim; the shim answers the release lookup and the tarball download
for ``robearlam/spend-tracker`` and passes every other request through, retrying transient
upstream errors. A faulty release is the same archive with a file edited.
"""

import functools
import io
import json
import re
import shlex
import socket
import subprocess
import tarfile
import time
import uuid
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

ROOT = Path(__file__).resolve().parents[2]
INSTALL_SCRIPT = ROOT / "install" / "spend-tracker-install.sh"
CT_SCRIPT = ROOT / "ct" / "spend-tracker.sh"
MIGRATIONS = "src/spend_tracker/db/migrations/versions"
REPOSITORY = "robearlam/spend-tracker"
SCRIPTS_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/main"
CORE_URL = "https://raw.githubusercontent.com/community-scripts/core/main"
APP_PORT = 7736
RELEASES_DIR = "/srv/releases"
RELEASES_PORT = 8765
BOOT_TIMEOUT_SECONDS = 90
START_TIMEOUT_SECONDS = 120
INSTALL_TIMEOUT_SECONDS = 1200

# Debian 13 with systemd, plus the packages ``build_container`` installs before the install
# script runs (``core/pve/backend.func``). ``iproute2`` and friends are in Proxmox's template.
IMAGE = "spend-tracker-installer-test"
DOCKERFILE = """\
FROM debian:13
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y systemd systemd-sysv dbus iproute2 iputils-ping \\
    ca-certificates sudo curl mc gnupg2 jq cron logrotate wget xz-utils bzip2 file less nano \\
    whiptail python3 perl lsof cpio
"""

# Rides out an upstream that briefly answers 408, 429 or 5xx, or times out; other failures
# (such as 404) still fail at once. A caller's own retry options come later, so they win.
CURL_RETRY = ("--retry", "5", "--retry-delay", "3", "--retry-max-time", "90")

# Sends the release lookup and the tarball download for this repository to the local server, and
# retries what still goes upstream. Local requests, such as health checks, are left as they are.
CURL_SHIM = f"""\
#!/bin/bash
retry=()
args=()
for arg in "$@"; do
  case "$arg" in
    https://api.github.com/repos/{REPOSITORY}/*)
      arg="http://127.0.0.1:{RELEASES_PORT}/api/${{arg#https://api.github.com/}}" ;;
    https://github.com/{REPOSITORY}/*)
      arg="http://127.0.0.1:{RELEASES_PORT}/web/${{arg#https://github.com/}}" ;;
    https://*)
      retry=({" ".join(CURL_RETRY)}) ;;
  esac
  args+=("$arg")
done
exec /usr/bin/curl "${{retry[@]}}" "${{args[@]}}"
"""

# The container shares the host's disk, which may be nearly full: report it as mostly empty to
# the shared storage check, and pass every other use of ``df`` through.
DF_SHIM = """\
#!/bin/bash
if [[ "$*" == "/ -P" ]]; then
  echo "Filesystem 1024-blocks Used Available Capacity Mounted on"
  echo "overlay 100 10 90 10% /"
  exit 0
fi
exec /usr/bin/df "$@"
"""

RUN_UPDATE = "env PHS_SILENT=1 TERM=dumb DIAGNOSTICS=no bash /root/spend-tracker.sh </dev/null"

# What ``build_container`` exports, then the install script run as ``lxc-attach`` runs it.
RUN_INSTALL = f"""\
export FUNCTIONS_FILE_PATH="$(cat /root/install.func)"
export DIAGNOSTICS=no APPLICATION="Spend Tracker" app=spend-tracker
export SESSION_ID="$1" RANDOM_UUID="$2" EXECUTION_ID="$2"
export INSTALL_LOG="/root/.install-$1.log" BUILD_LOG="/tmp/create-lxc-$1.log"
export CTID=100 CTTYPE=1 PCT_OSTYPE=debian PCT_OSVERSION=13 PCT_DISK_SIZE=6 var_ram=2048
export PCT_ARCH="$(dpkg --print-architecture)"
export VERBOSE=no MODE=default tz=UTC PASSWORD= SSH_ROOT=no SSH_AUTHORIZED_KEY=
export CACHER=no CACHER_IP= IPV6_METHOD=auto
export COMMUNITY_SCRIPTS_URL="{SCRIPTS_URL}"
export COMMUNITY_SCRIPTS_CORE_URL="{CORE_URL}"
bash -c "$(cat /root/spend-tracker-install.sh)" </dev/null
"""


def _docker(*args: str, data: bytes = b"", timeout: int = 300) -> bytes:
    """Run a docker command that must succeed; returns its standard output."""
    completed = subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607
        input=data,
        capture_output=True,
        check=False,
        timeout=timeout,
    )
    assert completed.returncode == 0, completed.stderr.decode(errors="replace")
    return completed.stdout


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@functools.cache
def _build_image() -> None:
    _docker("build", "-t", IMAGE, "-", data=DOCKERFILE.encode(), timeout=900)


class Fault(StrEnum):
    """What is wrong with a published release."""

    DOWNLOAD_FAILS = "download-fails"  # the tarball cannot be downloaded
    BUILD_FAILS = "build-fails"  # downloads, but building it fails
    # Builds, and migrates the database (a new revision that creates PROBE_TABLE, committed)
    # before the service fails to start.
    START_FAILS = "start-fails"


def _changes_for(files: dict[str, bytes], fault: Fault) -> dict[str, bytes]:
    """The files to replace or add, by path in the repository, to give a release ``fault``."""
    if fault is Fault.BUILD_FAILS:
        assert "scripts/build_assets.py" in files
        return {"scripts/build_assets.py": b"raise SystemExit(1)\n"}

    app = "src/spend_tracker/app.py"
    migrated = b"        upgrade_head(engine)\n"
    assert files[app].count(migrated) == 1
    head = max(
        match.group(1)
        for path in files
        if (match := re.fullmatch(rf"{MIGRATIONS}/(\d{{4}})_\w+\.py", path))
    )
    probe = f"""\
import sqlalchemy as sa
from alembic import op

revision = "{PROBE_TABLE}"
down_revision = "{head}"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("{PROBE_TABLE}", sa.Column("id", sa.Integer(), primary_key=True))
"""
    return {
        app: files[app].replace(migrated, migrated + b'        raise RuntimeError("probe")\n'),
        f"{MIGRATIONS}/9999_installer_probe.py": probe.encode(),
    }


def _with_fault(archive: bytes, prefix: str, fault: Fault) -> bytes:
    """``archive`` (a tar.gz with everything under ``prefix``) made faulty."""
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as source:
        members: dict[str, tuple[tarfile.TarInfo, bytes]] = {}
        for member in source.getmembers():
            content = source.extractfile(member) if member.isfile() else None
            members[member.name] = (member, content.read() if content else b"")
    files = {
        name.removeprefix(prefix): data
        for name, (member, data) in members.items()
        if member.isfile()
    }
    for path, data in _changes_for(files, fault).items():
        name = prefix + path
        member = members[name][0] if name in members else tarfile.TarInfo(name)
        member.size = len(data)
        members[name] = (member, data)
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as target:
        for member, data in members.values():
            target.addfile(member, io.BytesIO(data) if member.isfile() else None)
    return output.getvalue()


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

    # -- the install task --------------------------------------------------------------------

    def publish(self, version: str, *, fault: Fault | None = None) -> None:
        """Make ``version`` (such as ``v1.3.0``) the latest release."""
        api = f"{RELEASES_DIR}/api/repos/{REPOSITORY}/releases"
        tags = f"{RELEASES_DIR}/web/{REPOSITORY}/archive/refs/tags"
        self.output_of(f"mkdir -p {api} {tags} && rm -f {tags}/{version}.tar.gz")
        release = {"tag_name": version, "name": version, "draft": False, "prerelease": False}
        self._write(f"{api}/latest", json.dumps(release).encode())
        if fault is not Fault.DOWNLOAD_FAILS:
            prefix = f"{SERVICE}-{version.removeprefix('v')}/"
            archive = subprocess.run(  # noqa: S603
                ["git", "archive", "--format=tar.gz", f"--prefix={prefix}", "HEAD"],  # noqa: S607
                cwd=ROOT,
                capture_output=True,
                check=True,
            ).stdout
            if fault is not None:
                archive = _with_fault(archive, prefix, fault)
            self._write(f"{tags}/{version}.tar.gz", archive)
        self._write("/usr/local/bin/curl", CURL_SHIM.encode())
        self.output_of("chmod 755 /usr/local/bin/curl")
        self._serve_releases()

    def install(self) -> RunResult:
        """Run the install script, with the shared functions loaded as ``build_container`` loads
        them and install statistics off. On success, returns once ``/healthz`` answers."""
        self._write("/root/spend-tracker-install.sh", INSTALL_SCRIPT.read_bytes())
        self._write("/root/run-install.sh", RUN_INSTALL.encode())
        retry = shlex.join(CURL_RETRY)
        self.output_of(
            f"/usr/bin/curl -fsSL {retry} {CORE_URL}/lxc/install.func -o /root/install.func"
        )
        identifier = str(uuid.uuid4())
        session = identifier[:8]
        result = self.sh(
            f"bash /root/run-install.sh {session} {identifier}", timeout=INSTALL_TIMEOUT_SECONDS
        )
        failed = self.sh(f"test -e /root/.install-{session}.failed").exit_code == 0
        if failed and result.exit_code == 0:
            return RunResult(1, result.output)
        if result.exit_code == 0:
            self.wait_until_ready()
        return result

    def restart(self) -> None:
        """Restart the container; returns once ``/healthz`` answers again."""
        _docker("restart", self.container)
        self.wait_until_booted()
        self._serve_releases()
        self.wait_until_ready()

    def wait_until_booted(self) -> None:
        """Return once systemd has finished starting the container."""
        deadline = time.monotonic() + BOOT_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            state = self.sh("systemctl is-system-running").output.strip()
            if state in ("running", "degraded"):
                return
            time.sleep(1)  # polling a container that is starting
        raise AssertionError("systemd did not finish starting in the container")

    def wait_until_ready(self) -> None:
        """Return once the app's ``/healthz`` answers on ``base_url``."""
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{self.base_url}/healthz", timeout=2).status_code == 200:
                    return
            except httpx.TransportError:
                pass
            time.sleep(1)  # polling a service that is starting
        journal = self.sh(f"journalctl -u {SERVICE} -n 50 --no-pager").output
        raise AssertionError(f"The app did not answer in time\n{journal}")

    def kill_service(self) -> None:
        """Kill the service's main process; returns once a new one answers."""
        show = f"systemctl show -p MainPID --value {SERVICE}"
        old = self.output_of(show)
        self.output_of(f"kill -KILL {old}")
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while self.output_of(show) in (old, "0"):
            assert time.monotonic() < deadline, "The service was not restarted"
            time.sleep(1)  # polling systemd
        self.wait_until_ready()

    def _write(self, path: str, data: bytes) -> None:
        _docker("exec", "-i", self.container, "bash", "-c", f"cat > {shlex.quote(path)}", data=data)

    def _serve_releases(self) -> None:
        """Start the release server on the container's loopback, if it is not running."""
        probe = f"/usr/bin/curl -fs -o /dev/null http://127.0.0.1:{RELEASES_PORT}/"
        if self.sh(probe).exit_code == 0:
            return
        _docker(
            "exec",
            "-d",
            self.container,
            "python3",
            "-m",
            "http.server",
            str(RELEASES_PORT),
            "--bind",
            "127.0.0.1",
            "--directory",
            RELEASES_DIR,
        )
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while self.sh(probe).exit_code != 0:
            assert time.monotonic() < deadline, "The release server did not start"
            time.sleep(0.2)  # polling the release server

    # -- the update task ---------------------------------------------------------------------

    def update(self) -> RunResult:
        """Run ``ct/spend-tracker.sh`` inside the container, without prompts, to update."""
        self._write("/root/spend-tracker.sh", CT_SCRIPT.read_bytes())
        self._write("/usr/local/bin/df", DF_SHIM.encode())
        self.output_of("chmod 755 /usr/local/bin/df")
        result = self.sh(RUN_UPDATE, timeout=INSTALL_TIMEOUT_SECONDS)
        if result.exit_code == 0:
            self.wait_until_ready()
        return result

    # -- shared ------------------------------------------------------------------------------

    def sh(self, command: str, *, input_text: str | None = None, timeout: int = 300) -> RunResult:
        """Run a shell command in the container as root."""
        # Not a login shell: the install adds a profile.d script that prints a banner into one.
        completed = subprocess.run(  # noqa: S603
            ["docker", "exec", "-i", self.container, "bash", "-c", command],  # noqa: S607
            input=input_text or "",
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            timeout=timeout,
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
    _build_image()
    name = f"st-installer-{uuid.uuid4().hex[:8]}"
    # A fixed host port, so ``base_url`` stays valid across a restart.
    port = _free_port()
    try:
        _docker(
            "run",
            "-d",
            "--name",
            name,
            "--privileged",
            "--cgroupns=host",
            # systemd shuts down cleanly on this signal, not on SIGTERM.
            "--stop-signal",
            "SIGRTMIN+3",
            "-v",
            "/sys/fs/cgroup:/sys/fs/cgroup:rw",
            "--tmpfs",
            "/run",
            "--tmpfs",
            "/run/lock",
            "-p",
            f"127.0.0.1:{port}:{APP_PORT}",
            IMAGE,
            "/sbin/init",
        )
        machine = Machine(f"http://127.0.0.1:{port}", name)
        machine.wait_until_booted()
        yield machine
    finally:
        subprocess.run(  # noqa: S603
            ["docker", "rm", "-f", "-v", name],  # noqa: S607
            capture_output=True,
            check=False,
        )
