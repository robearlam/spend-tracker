"""The committed favicon files, the mark they are drawn from and how they reach the image."""

import re
import struct
import tomllib
from pathlib import Path

import pytest
from scripts.make_icons import ico_bytes

from tests.support.dockerignore import is_ignored, read_patterns

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "src" / "spend_tracker" / "web"
ICONS = WEB / "static" / "icons"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ICON_NAMES = ("favicon.svg", "favicon.ico", "apple-touch-icon.png")


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _png_size(data: bytes) -> tuple[int, int]:
    """Width and height from the IHDR chunk, which always comes first."""
    assert data[:8] == PNG_SIGNATURE
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def _ico_entries(data: bytes) -> list[tuple[int, int, bytes]]:
    """(width, height, image bytes) for every directory entry."""
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind) == (0, 1)
    entries: list[tuple[int, int, bytes]] = []
    for index in range(count):
        width, height, _, _, _, _, length, offset = struct.unpack_from(
            "<BBBBHHII", data, 6 + 16 * index
        )
        entries.append((width, height, data[offset : offset + length]))
    return entries


def test_ico_bytes_writes_a_directory_entry_for_each_image() -> None:
    first, second = b"first image", b"the second image"
    data = ico_bytes([(16, first), (32, second)])

    assert _ico_entries(data) == [(16, 16, first), (32, 32, second)]
    start = 6 + 2 * 16
    assert struct.unpack_from("<II", data, 6 + 8) == (len(first), start)
    assert struct.unpack_from("<II", data, 22 + 8) == (len(second), start + len(first))
    assert len(data) == start + len(first) + len(second)


def test_the_committed_ico_holds_a_16_and_a_32_pixel_png() -> None:
    entries = _ico_entries((ICONS / "favicon.ico").read_bytes())

    assert [(width, height) for width, height, _ in entries] == [(16, 16), (32, 32)]
    for width, height, image in entries:
        assert _png_size(image) == (width, height)


def test_the_touch_icon_is_a_180_pixel_png() -> None:
    assert _png_size((ICONS / "apple-touch-icon.png").read_bytes()) == (180, 180)


def test_the_mark_is_the_sidebar_brand_path_on_the_light_accent() -> None:
    svg = _text(ICONS / "favicon.svg")
    macro = _text(WEB / "templates" / "macros" / "icons.html")
    brand = re.search(r'name == "brand" -%}\s*<path d="([^"]+)"', macro)
    accent = re.search(r"--color-accent:\s*(#[0-9a-f]{6});", _text(ROOT / "frontend/tokens.css"))
    assert brand is not None
    assert accent is not None

    assert re.findall(r' d="([^"]+)"', svg) == [brand.group(1)]
    assert re.findall(r'<rect [^>]*fill="([^"]+)"', svg) == [accent.group(1)]
    for forbidden in ("<script", "style=", "href"):
        assert forbidden not in svg


def test_only_base_html_has_a_head_so_every_templated_page_gets_the_links() -> None:
    templates = WEB / "templates"
    with_head = [
        path.relative_to(templates).as_posix()
        for path in templates.rglob("*.html")
        if re.search(r"<head[\s>]", _text(path))
    ]

    assert with_head == ["base.html"]


@pytest.mark.parametrize("name", ICON_NAMES)
def test_each_icon_exists_and_is_part_of_the_image_build(name: str) -> None:
    path = ICONS / name
    patterns = read_patterns(_text(ROOT / ".dockerignore"))

    assert path.is_file()
    assert not is_ignored(path.relative_to(ROOT).as_posix(), patterns)


def test_the_wheel_packages_the_whole_source_tree() -> None:
    project = tomllib.loads(_text(ROOT / "pyproject.toml"))

    assert "src/spend_tracker" in project["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
