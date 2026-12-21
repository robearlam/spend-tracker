"""The layout signature: the normalised header row of the transaction table."""

import re

from spend_tracker.domain.statement_reader.models import ExtractedDocument
from spend_tracker.domain.statement_reader.period import starts_with_date
from spend_tracker.domain.statement_reader.tokens import HEADER_VOCABULARY
from spend_tracker.domain.thresholds import MIN_HEADER_WORDS


def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def is_header_line(text: str) -> bool:
    """True when ``text`` reads like a table header (it holds enough header words)."""
    words = re.findall(r"[a-z]+", text.lower())
    return sum(1 for word in words if word in HEADER_VOCABULARY) >= MIN_HEADER_WORDS


def layout_signature(document: ExtractedDocument, date_format: str) -> str | None:
    """The last header-like line before the first dated line, else the first header table row."""
    lines = [line for page in document.pages for line in page.lines]
    first_dated = next(
        (index for index, line in enumerate(lines) if starts_with_date(line, date_format)),
        len(lines),
    )
    for line in reversed(lines[:first_dated]):
        if is_header_line(line):
            return _normalise(line)
    for page in document.pages:
        for table in page.tables:
            for row in table:
                joined = _normalise(" ".join(cell for cell in row if cell))
                if is_header_line(joined):
                    return joined
    return None
