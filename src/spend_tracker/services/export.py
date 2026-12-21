"""Export every transaction as CSV, streamed in chunks so memory stays flat (ADR-004).

Read only: nothing is committed. The text starts with a UTF-8 byte order mark so a spreadsheet
shows symbols and the real minus sign correctly.
"""

import csv
import io
import logging
from collections.abc import Iterator

from sqlalchemy.orm import Session

from spend_tracker.db.repositories import transactions as transaction_queries
from spend_tracker.domain.currencies import Currency, get_currency
from spend_tracker.domain.export import CSV_HEADER, export_cells
from spend_tracker.services import imports

logger = logging.getLogger(__name__)

EXPORT_CHUNK_ROWS = 500
BYTE_ORDER_MARK = "\ufeff"


def _line(cells: list[str] | tuple[str, ...]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\r\n").writerow(cells)
    return buffer.getvalue()


def transactions_csv(session: Session) -> Iterator[str]:
    """The CSV text of every transaction: the header with a BOM first, then one string per
    ``EXPORT_CHUNK_ROWS`` rows (ordered by date, then id). The account's currency is read now;
    the rows are read as the iterator is consumed."""
    currency = get_currency(imports.display_settings(session).currency)
    return _generate(session, currency)


def _generate(session: Session, currency: Currency) -> Iterator[str]:
    yield BYTE_ORDER_MARK + _line(CSV_HEADER)
    total = 0
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    in_chunk = 0
    for record in transaction_queries.export_records(session, EXPORT_CHUNK_ROWS):
        writer.writerow(export_cells(record, currency))
        total += 1
        in_chunk += 1
        if in_chunk == EXPORT_CHUNK_ROWS:
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()
            in_chunk = 0
    if in_chunk:
        yield buffer.getvalue()
    logger.info("CSV export: %d transactions", total)
