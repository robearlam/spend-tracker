"""Fake for the ``PdfExtractor`` port."""

from spend_tracker.domain.statement_reader.models import ExtractedDocument, ExtractedPage


class FakePdfExtractor:
    """Returns the pages a test sets; ``pages_by_name`` wins over ``pages`` for a known file."""

    def __init__(
        self,
        pages: list[ExtractedPage] | None = None,
        pages_by_name: dict[str, list[ExtractedPage]] | None = None,
    ) -> None:
        self.pages: list[ExtractedPage] = pages or []
        self.pages_by_name: dict[str, list[ExtractedPage]] = pages_by_name or {}
        self.fail_with: Exception | None = None
        self.calls: list[str] = []

    def extract(self, file_name: str, content: bytes) -> ExtractedDocument:
        self.calls.append(file_name)
        if self.fail_with is not None:
            raise self.fail_with
        return ExtractedDocument(list(self.pages_by_name.get(file_name, self.pages)))
