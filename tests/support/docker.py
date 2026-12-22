"""Run the real image with ``docker compose`` for the Feature 9 acceptance tests.

Always a throwaway project (``-p st-test``) on a free port; teardown runs ``down -v``.
"""

import json
import os
import re
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "st-test"
START_TIMEOUT_SECONDS = 120
DEFAULT_PORT = 7736  # the host port docker-compose.yml publishes when SPEND_TRACKER_PORT is unset


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Compose:
    def __init__(self, port: int, *, default_port: bool = False) -> None:
        self.port = port
        self.base_url = f"http://127.0.0.1:{port}"
        self.default_port = default_port

    def run(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "SPEND_TRACKER_PORT": str(self.port)}
        options: list[str] = []
        if self.default_port:
            # Neither the shell nor a local .env file may choose the port.
            del env["SPEND_TRACKER_PORT"]
            options = ["--env-file", os.devnull]
        return subprocess.run(  # noqa: S603
            ["docker", "compose", "-p", PROJECT, *options, *args],  # noqa: S607
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=check,
        )

    def up(self) -> None:
        self.run("up", "-d", "--build")
        self.wait_until_ready()

    def down(self, *, volumes: bool = False) -> None:
        self.run("down", *(["-v"] if volumes else []), check=False)

    def exec(self, *command: str) -> str:
        return self.run("exec", "-T", "app", *command).stdout.strip()

    def wait_until_ready(self) -> None:
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{self.base_url}/healthz", timeout=2).status_code == 200:
                    return
            except httpx.TransportError:
                pass
            time.sleep(1)  # polling a container that is starting, not waiting on the UI
        raise RuntimeError("The container did not become healthy in time")

    def _inspect(self, template: str) -> str:
        container = self.run("ps", "-q", "app").stdout.strip()
        return subprocess.run(  # noqa: S603
            ["docker", "inspect", "-f", template, container],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def published_ports(self) -> dict[str, list[tuple[str, str]]]:
        """Container port (``7736/tcp``) to the ``(host ip, host port)`` pairs publishing it."""
        ports = json.loads(self._inspect("{{json .NetworkSettings.Ports}}"))
        return {
            name: [(b["HostIp"], b["HostPort"]) for b in bindings]
            for name, bindings in ports.items()
            if bindings
        }

    def wait_until_healthy(self) -> str:
        """Wait for Docker's own health check to decide; returns its status."""
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        status = ""
        while time.monotonic() < deadline:
            status = self._inspect("{{.State.Health.Status}}")
            if status != "starting":
                break
            time.sleep(2)  # polling Docker's health check
        return status

    def create_account(self, *, username: str, password: str) -> None:
        """Create the account over HTTP, the way the setup page's form does."""
        with httpx.Client(base_url=self.base_url) as browser:
            page = browser.get("/setup")
            match = re.search(r'name="csrf_token"\s+value="([^"]+)"', page.text)
            assert match, "The create-account page has no CSRF token"
            response = browser.post(
                "/setup",
                data={
                    "csrf_token": match.group(1),
                    "username": username,
                    "password": password,
                    "confirm_password": password,
                    "currency": "AUD",
                    "date_format": "DD/MM/YYYY",
                },
            )
            assert response.status_code in (200, 302, 303)


@contextmanager
def compose_project(*, default_port: bool = False) -> Iterator[Compose]:
    """A throwaway project on a free port, or on the compose file's own default port."""
    port = DEFAULT_PORT if default_port else _free_port()
    compose = Compose(port, default_port=default_port)
    try:
        yield compose
    finally:
        compose.down(volumes=True)
