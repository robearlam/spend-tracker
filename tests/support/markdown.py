"""Read sections of the project's Markdown files."""

import re


def section(markdown: str, heading: str) -> str:
    """The text under the first heading starting with ``heading``, up to the next one as high."""
    match = re.search(rf"^(#+) {re.escape(heading)}.*?$", markdown, re.MULTILINE)
    assert match, f"No section called {heading!r}"
    level = len(match.group(1))
    rest = markdown[match.end() :]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest
