"""Small helpers for reading what a page shows the user."""

from html.parser import HTMLParser

MINUS = "\u2212"
_SKIPPED_TAGS = {"script", "style", "head", "template"}


def money_text(amount: str) -> str:
    """Spell a PRD amount the way the UI renders it: ``-$15.00`` becomes ``\u2212$15.00``."""
    return amount.replace("-", MINUS, 1) if amount.startswith("-") else amount


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIPPED_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


def visible_text(html: str) -> str:
    """The text of a page with scripts and styles dropped and whitespace collapsed."""
    extractor = _TextExtractor()
    extractor.feed(html)
    return " ".join(" ".join(extractor.parts).split())
