#!/usr/bin/env python3
"""Render favicon.ico and apple-touch-icon.png from favicon.svg (ADR-005).

Run by hand after changing the mark, as ``uv run python scripts/make_icons.py``, and commit the
two files it writes beside the SVG. It needs Playwright's Chromium.
"""

import os
import struct
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ICONS = Path(__file__).resolve().parents[1] / "src" / "spend_tracker" / "web" / "static" / "icons"
ICO_SIZES = (16, 32)
TOUCH_ICON_SIZE = 180
ROUNDED_CORNERS = ' rx="7"'


def ico_bytes(images: list[tuple[int, bytes]]) -> bytes:
    """Wrap square PNG images, given as (size in pixels, PNG bytes), in an ICO file."""
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + struct.calcsize("<BBBBHHII") * len(images)
    directory = b""
    for size, data in images:
        directory += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return header + directory + b"".join(data for _, data in images)


def _render(page: Page, svg: str, size: int) -> bytes:
    page.set_viewport_size({"width": size, "height": size})
    page.set_content(
        "<!DOCTYPE html><style>html,body{margin:0;padding:0}"
        f"svg{{display:block;width:{size}px;height:{size}px}}</style>{svg}"
    )
    return page.screenshot(omit_background=True)


def main() -> int:
    svg = (ICONS / "favicon.svg").read_text(encoding="utf-8")
    if ROUNDED_CORNERS not in svg:
        raise ValueError(f"favicon.svg has no{ROUNDED_CORNERS} to remove for the touch icon")
    args = ["--single-process"] if os.environ.get("FACTORY_SANDBOX") == "1" else []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=args)
        try:
            page = browser.new_page()
            ico = ico_bytes([(size, _render(page, svg, size)) for size in ICO_SIZES])
            touch = _render(page, svg.replace(ROUNDED_CORNERS, ""), TOUCH_ICON_SIZE)
        finally:
            browser.close()
    (ICONS / "favicon.ico").write_bytes(ico)
    (ICONS / "apple-touch-icon.png").write_bytes(touch)
    print("Wrote favicon.ico and apple-touch-icon.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
