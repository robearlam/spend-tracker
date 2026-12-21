"""Where a form may send the browser after a change (the ``next`` field)."""

from urllib.parse import urlsplit


def same_site_path(value: str | None, section: str) -> str:
    """``value`` when it is a URL inside ``section`` on this site, else ``section`` itself.

    Accepted: the section path alone, or followed by ``/...`` or ``?...`` (``/categories``,
    ``/categories?q=x``, ``/categories/rules/3/edit``). Refused: another host or scheme,
    ``//host``, a backslash or control character, a ``..`` segment, and a path that only starts
    with the section's letters (``/categoriesfoo``).
    """
    if not value or not value.isprintable() or "\\" in value or value.startswith("//"):
        return section
    if value != section and not value.startswith((section + "/", section + "?")):
        return section
    parts = urlsplit(value)
    if parts.scheme or parts.netloc or ".." in parts.path.split("/"):
        return section
    return value
