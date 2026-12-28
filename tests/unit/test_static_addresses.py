"""Static file addresses are built by ``static_url`` and nowhere else (ADR-015)."""

from pathlib import Path

import pytest
from starlette.applications import Starlette
from starlette.requests import Request

from spend_tracker.web.templating import STATIC_DIR, WEB_DIR, templates

FRONTEND_DIR = Path(__file__).parents[2] / "frontend"


def _files(directory: Path, pattern: str) -> list[Path]:
    found = sorted(path for path in directory.rglob(pattern) if path.is_file())
    assert found, f"no {pattern} files under {directory}"
    return found


def test_no_template_has_a_literal_static_address() -> None:
    offenders = [
        path.name
        for path in _files(WEB_DIR / "templates", "*")
        if "/static/" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_hand_written_styles_and_scripts_name_no_static_files() -> None:
    sources = _files(FRONTEND_DIR, "*.css") + _files(STATIC_DIR / "js", "*")
    offenders = []
    for path in sources:
        lines = path.read_text(encoding="utf-8").splitlines()
        if path.suffix == ".css":
            # A Tailwind @source line is a build-time file path that no browser requests.
            lines = [line for line in lines if not line.strip().startswith("@source")]
        text = "\n".join(lines)
        if "/static/" in text or "url(" in text:
            offenders.append(path.name)

    assert offenders == []


@pytest.mark.parametrize(
    ("version", "encoded"),
    [("0.3.0", "0.3.0"), ("0.2.2.dev22+gab/3bb78", "0.2.2.dev22%2Bgab%2F3bb78")],
)
def test_static_url_ends_in_the_url_encoded_version(version: str, encoded: str) -> None:
    app = Starlette()
    app.state.version = version
    request = Request({"type": "http", "app": app})

    address = templates.env.from_string("{{ static_url('js/app.js') }}").render(request=request)

    assert address == f"/static/js/app.js?v={encoded}"
