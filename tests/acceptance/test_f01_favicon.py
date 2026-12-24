"""PRD 005: every page has a favicon, served without a login (ADR-005)."""

import pytest

from tests.support.html import link_tags
from tests.support.site import Site

PENDING = "pending: favicon"


def _icons(site: Site, path: str) -> list[dict[str, str]]:
    page = site.get(path)
    assert page.status_code == 200, f"{path} answered {page.status_code}"
    return [tag for tag in link_tags(page.text) if tag.get("rel") in ("icon", "apple-touch-icon")]


@pytest.mark.skip(reason=PENDING)
def test_f01_every_page_names_a_favicon_that_needs_no_login(site: Site) -> None:
    """PRD 005: open `/login` while logged out -> the page names a favicon, and requesting its
    address returns an image, not a redirect. There is an SVG, a PNG or ICO fallback and a
    180x180 icon, on the create-account page and the dashboard too."""
    setup = _icons(site, "/setup")
    site.create_account()
    login = _icons(site, "/login")

    assert setup == login
    addresses = {tag["href"] for tag in login}
    assert all(address.startswith("/") and not address.startswith("//") for address in addresses)
    types: set[str] = set()
    for tag in login:
        image = site.get(tag["href"])
        assert image.status_code == 200, f"{tag['href']} answered {image.status_code}"
        content_type = image.headers["content-type"]
        assert content_type.startswith("image/")
        if tag["rel"] == "icon":
            types.add(content_type)
        else:
            assert image.content[:8] == b"\x89PNG\r\n\x1a\n"
            size = (
                int.from_bytes(image.content[16:20], "big"),
                int.from_bytes(image.content[20:24], "big"),
            )
            assert size == (180, 180)
    assert any(tag["rel"] == "apple-touch-icon" for tag in login)
    assert "image/svg+xml" in types
    assert len(types) > 1

    site.login()
    assert _icons(site, "/dashboard") == login
