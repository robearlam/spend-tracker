"""The installer tests' ``curl`` shim and retry options, checked without a container."""

import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from tests.support.installer import CURL_RETRY, CURL_SHIM, RELEASES_PORT, REPOSITORY

LOCAL = f"http://127.0.0.1:{RELEASES_PORT}"


def _arguments_passed_on(directory: Path, *arguments: str) -> list[str]:
    """What the shim gives the real ``curl``, which is replaced by one that prints them."""
    stub = directory / "real-curl"
    stub.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    stub.chmod(0o755)
    shim = directory / "curl"
    shim.write_text(CURL_SHIM.replace("/usr/bin/curl", str(stub)))
    completed = subprocess.run(  # noqa: S603
        ["bash", str(shim), *arguments],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.splitlines()


def test_shim_retries_a_request_that_goes_upstream(tmp_path: Path) -> None:
    url = "https://raw.githubusercontent.com/community-scripts/core/main/core/build.func"
    assert _arguments_passed_on(tmp_path, "-fsSL", url) == [*CURL_RETRY, "-fsSL", url]


@pytest.mark.parametrize(
    ("asked", "passed_on"),
    [
        ("http://127.0.0.1:7736/healthz", "http://127.0.0.1:7736/healthz"),
        (
            f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
            f"{LOCAL}/api/repos/{REPOSITORY}/releases/latest",
        ),
        (
            f"https://github.com/{REPOSITORY}/archive/refs/tags/v1.3.0.tar.gz",
            f"{LOCAL}/web/{REPOSITORY}/archive/refs/tags/v1.3.0.tar.gz",
        ),
    ],
)
def test_shim_leaves_local_requests_without_retries(
    tmp_path: Path, asked: str, passed_on: str
) -> None:
    assert _arguments_passed_on(tmp_path, "-fs", asked) == ["-fs", passed_on]


class _UnavailableOnce(BaseHTTPRequestHandler):
    requests = 0

    def do_GET(self) -> None:
        type(self).requests += 1
        if type(self).requests == 1:
            self.send_error(503)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"functions")

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def unavailable_once() -> Iterator[str]:
    _UnavailableOnce.requests = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), _UnavailableOnce)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/build.func"
    server.shutdown()
    thread.join()
    server.server_close()


def test_retry_options_recover_from_a_503(unavailable_once: str) -> None:
    completed = subprocess.run(  # noqa: S603
        ["curl", "-fsSL", "--noproxy", "*", *CURL_RETRY, unavailable_once],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert (completed.returncode, completed.stdout) == (0, "functions")
    assert _UnavailableOnce.requests == 2
