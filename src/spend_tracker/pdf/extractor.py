"""The pdfplumber adapter for the ``PdfExtractor`` port. The only module that imports pdfplumber."""

import io
import logging

import pdfplumber

from spend_tracker.domain.errors import UnreadablePdfError
from spend_tracker.domain.statement_reader.models import ExtractedDocument, ExtractedPage
from spend_tracker.domain.thresholds import PDF_PAGE_CAP

logger = logging.getLogger(__name__)

# pdfminer logs the text it reads at DEBUG. Pin its level so statement contents can never reach
# the logs, whatever level the root logger is given.
logging.getLogger("pdfminer").setLevel(logging.WARNING)


class PdfplumberExtractor:
    def extract(self, file_name: str, content: bytes) -> ExtractedDocument:
        try:
            return self._extract(content)
        except UnreadablePdfError:
            raise
        except Exception as error:  # the library boundary: any failure means "can't read it"
            logger.info("PDF could not be opened (%s)", type(error).__name__)
            raise UnreadablePdfError from error

    def _extract(self, content: bytes) -> ExtractedDocument:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if len(pdf.pages) > PDF_PAGE_CAP:
                raise UnreadablePdfError
            pages: list[ExtractedPage] = []
            for index, page in enumerate(pdf.pages, start=1):
                lines = [
                    text for line in page.extract_text_lines() if (text := line["text"].strip())
                ]
                pages.append(ExtractedPage(index, lines, _tables(page)))
        if not any(page.lines for page in pages):
            raise UnreadablePdfError
        return ExtractedDocument(pages)


def _tables(page: pdfplumber.page.Page) -> list[list[list[str]]]:
    try:
        raw = page.extract_tables()
    except Exception:  # tables only help find a header; a failure here never fails the read
        return []
    return [[[cell or "" for cell in row] for row in table] for table in raw]
