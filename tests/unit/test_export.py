"""The CSV export's pure helpers: cell escaping, exact amounts and the row of a transaction."""

from dataclasses import replace
from datetime import date
from typing import Any

import pytest

from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.export import (
    CSV_HEADER,
    ExportTransaction,
    decimal_amount,
    escape_cell,
    export_cells,
)

BASE = ExportTransaction(
    id=7,
    date=date(2026, 11, 1),
    description="EXAMPLE WINE CELLARS",
    merchant="Example Wine Cellars",
    category_name="Groceries",
    type="purchase",
    amount_minor=5535,
    note=None,
    edited=False,
    original_date=date(2026, 11, 1),
    original_amount_minor=5535,
    original_type="purchase",
    import_batch_id=3,
)


def _tx(**changes: Any) -> ExportTransaction:
    return replace(BASE, **changes)


@pytest.mark.parametrize(
    ("amount_minor", "expected"),
    [(0, "0.00"), (5, "0.05"), (5535, "55.35"), (123456, "1234.56"), (150000, "1500.00")],
)
def test_decimal_amount(amount_minor: int, expected: str) -> None:
    assert decimal_amount(amount_minor) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=SUM(A1)", "'=SUM(A1)"),
        ("+61", "'+61"),
        ("-5", "'-5"),
        ("@cmd", "'@cmd"),
        ("SAFE", "SAFE"),
        ("", ""),
        ("'=x", "'=x"),
        (" =x", " =x"),
    ],
)
def test_escape_cell(value: str, expected: str) -> None:
    assert escape_cell(value) == expected


def test_header_has_the_fourteen_columns() -> None:
    assert len(CSV_HEADER) == 14
    assert CSV_HEADER[0] == "ID"
    assert CSV_HEADER[-1] == "Import ID"


def test_purchase_cells() -> None:
    cells = export_cells(_tx(), get_currency("AUD"))
    assert cells == [
        "7",
        "2026-11-01",
        "EXAMPLE WINE CELLARS",
        "Example Wine Cellars",
        "Groceries",
        "Purchase",
        "55.35",
        "$55.35",
        "",
        "no",
        "2026-11-01",
        "55.35",
        "Purchase",
        "3",
    ]
    assert len(cells) == len(CSV_HEADER)


def test_refund_shows_a_negative_display_amount_and_a_positive_exact_amount() -> None:
    cells = export_cells(
        _tx(type="refund", original_type="refund", amount_minor=1500, original_amount_minor=1500),
        get_currency("AUD"),
    )
    assert cells[5] == "Refund"
    assert cells[6] == "15.00"
    assert cells[7] == "\u2212$15.00"
    assert cells[12] == "Refund"


def test_repayment_is_shown_as_a_positive_amount() -> None:
    cells = export_cells(
        _tx(type="repayment", original_type="repayment", amount_minor=20000), get_currency("AUD")
    )
    assert cells[5] == "Repayment"
    assert cells[7] == "$200.00"


def test_edited_transaction_keeps_original_values_and_a_note() -> None:
    cells = export_cells(
        _tx(
            date=date(2026, 10, 30),
            amount_minor=4535,
            edited=True,
            note="gift",
        ),
        get_currency("AUD"),
    )
    assert cells[1] == "2026-10-30"
    assert cells[6] == "45.35"
    assert cells[8] == "gift"
    assert cells[9] == "yes"
    assert cells[10] == "2026-11-01"
    assert cells[11] == "55.35"


def test_zero_decimal_currency_keeps_the_exact_amount() -> None:
    cells = export_cells(
        _tx(amount_minor=150000, original_amount_minor=150000), get_currency("JPY")
    )
    assert cells[6] == "1500.00"
    assert cells[7] == "\u00a51,500"


def test_every_cell_is_escaped() -> None:
    cells = export_cells(
        _tx(description="=SUM(A1)", note="@home", category_name="+Fun"), get_currency("AUD")
    )
    assert cells[2] == "'=SUM(A1)"
    assert cells[4] == "'+Fun"
    assert cells[8] == "'@home"
