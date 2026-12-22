"""Run the real ``spend-tracker serve`` command as a separate process, as a user would."""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

START_TIMEOUT_SECONDS = 60


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _assert_nothing_listens(port: int) -> None:
    with socket.socket() as sock:
        answered = sock.connect_ex(("127.0.0.1", port)) == 0
    assert not answered, f"Something else is already listening on port {port}"


@contextmanager
def served(directory: Path, port: int, *args: str) -> Iterator[str]:
    """``spend-tracker serve *args`` on a fresh data folder in ``directory``.

    ``port`` is where the command is expected to listen. Yields its base URL once ``/healthz``
    answers, and stops the process afterwards.
    """
    _assert_nothing_listens(port)
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPEND_TRACKER_")}
    env["SPEND_TRACKER_DATA_DIR"] = str(directory / "data")
    command = [str(Path(sys.executable).with_name("spend-tracker")), "serve", *args]
    log = directory / "serve.log"
    base_url = f"http://127.0.0.1:{port}"
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(  # noqa: S603
            command, cwd=directory, env=env, stdout=output, stderr=subprocess.STDOUT
        )
        try:
            _wait_until_ready(process, base_url, log)
            yield base_url
        finally:
            process.terminate()
            process.wait(timeout=10)


def _wait_until_ready(process: subprocess.Popen[bytes], base_url: str, log: Path) -> None:
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        assert process.poll() is None, log.read_text(encoding="utf-8")
        try:
            if httpx.get(f"{base_url}/healthz", timeout=2).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.2)  # polling a process that is starting
    raise AssertionError(f"Nothing answered on {base_url}: {log.read_text(encoding='utf-8')}")
