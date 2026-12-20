"""Hand-written ``ExtractedDocument``s for reader tests."""

from collections.abc import Sequence

from spend_tracker.domain.statement_reader.models import ExtractedDocument, ExtractedPage


def document(*lines: str, tables: list[list[list[str]]] | None = None) -> ExtractedDocument:
    """A one-page document with these lines (and tables, when given)."""
    return ExtractedDocument([ExtractedPage(1, list(lines), tables or [])])


def pages(*per_page: Sequence[str]) -> ExtractedDocument:
    """A document with one page per sequence of lines."""
    return ExtractedDocument(
        [ExtractedPage(number, list(lines)) for number, lines in enumerate(per_page, start=1)]
    )
