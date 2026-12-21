"""The CSV export of every transaction: the columns, the cell text and the formula-injection rule.

Pure functions: the service reads the rows and writes the file. Amounts in the CSV are unsigned,
exact two-decimal numbers (the sign lives in ``Type``), so the ``-`` escape never touches them.
"""

import datetime as dt
from dataclasses import dataclass

from spend_tracker.domain.currencies import Currency
from spend_tracker.domain.money import format_money
from spend_tracker.domain.transaction_type import TransactionType

CSV_HEADER: tuple[str, ...] = (
    "ID",
    "Date",
    "Description",
    "Merchant",
    "Category",
    "Type",
    "Amount",
    "Display amount",
    "Note",
    "Edited",
    "Original date",
    "Original amount",
    "Original type",
    "Import ID",
)

# A cell starting with one of these may be read as a formula by a spreadsheet (ADR-004).
FORMULA_PREFIXES = ("=", "+", "-", "@")


@dataclass(frozen=True, slots=True)
class ExportTransaction:
    """One transaction as the export needs it: effective and original values."""

    id: int
    date: dt.date
    description: str
    merchant: str
    category_name: str
    type: str
    amount_minor: int
    note: str | None
    edited: bool
    original_date: dt.date
    original_amount_minor: int
    original_type: str
    import_batch_id: int


def escape_cell(value: str) -> str:
    """Prefix ``'`` to a cell starting with ``=``, ``+``, ``-`` or ``@``; others are unchanged."""
    if value[:1] in FORMULA_PREFIXES:
        return f"'{value}"
    return value


def decimal_amount(amount_minor: int) -> str:
    """Hundredths as a two-decimal number with no symbol or separators: ``5535`` is ``55.35``."""
    whole, fraction = divmod(amount_minor, 100)
    return f"{whole}.{fraction:02d}"


def export_cells(tx: ExportTransaction, currency: Currency) -> list[str]:
    """The CSV row of a transaction, in ``CSV_HEADER`` order, every cell escaped."""
    shown = -tx.amount_minor if tx.type == TransactionType.REFUND else tx.amount_minor
    cells = [
        str(tx.id),
        tx.date.isoformat(),
        tx.description,
        tx.merchant,
        tx.category_name,
        tx.type.capitalize(),
        decimal_amount(tx.amount_minor),
        format_money(shown, currency),
        tx.note or "",
        "yes" if tx.edited else "no",
        tx.original_date.isoformat(),
        decimal_amount(tx.original_amount_minor),
        tx.original_type.capitalize(),
        str(tx.import_batch_id),
    ]
    return [escape_cell(cell) for cell in cells]
