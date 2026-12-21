"""Totals and layout signature found by the reader."""

import pytest

from spend_tracker.domain.statement_reader import ReaderOptions, read_statement
from tests.support import statements
from tests.support.documents import document

OPTIONS = ReaderOptions(date_format="DD/MM/YYYY", currency="AUD")


@pytest.mark.parametrize(
    ("lines", "purchases", "credits"),
    [
        (["Total purchases    $1,195.20"], 119520, None),
        (["Total purchases    $1,195.20", "Total credits   $15.00"], 119520, 1500),
        (["Purchases   $50.00"], 5000, None),
        (["Total debits  $50.00", "Debits  $60.00"], 5000, None),
        (["Purchases $60.00", "Total purchases $50.00"], 5000, None),
        (["Credits and refunds   $15.00"], None, 1500),
        (["Total refunds $20.00"], None, 2000),
        (["Total credits"], None, None),
        (["Opening balance $10.00"], None, None),
        ([], None, None),
        (["Purchases and credits  $10.00  $20.00"], None, None),
        (["Purchases  $50.00  $20.00"], 5000, None),
        (["Credits  $15.00  $99.00"], None, 1500),
        (["Purchases  $50.00 Purchases  $60.00"], None, None),
        (["Purchases and credits  $10.00  $20.00", "Total purchases  $5.00"], 500, None),
    ],
)
def test_totals(lines: list[str], purchases: int | None, credits: int | None) -> None:
    result = read_statement(document(*lines), OPTIONS)
    assert (result.totals.purchases_minor, result.totals.credits_minor) == (purchases, credits)


def test_a_dated_line_is_never_a_totals_line() -> None:
    result = read_statement(document("01/11/2026  Total purchases  $5.00"), OPTIONS)
    assert result.totals.purchases_minor is None


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (statements.LAYOUT_A_HEADER, "processed transaction card description amount balance"),
        (statements.LAYOUT_B_HEADER, "date description amount"),
        (statements.LAYOUT_C_HEADER, "date description amount"),
    ],
)
def test_layout_signature_is_the_normalised_header_row(header: str, expected: str) -> None:
    result = read_statement(
        document("EXAMPLE CARD STATEMENT", header, "2026-11-01  EXAMPLE SHOP  5.00"), OPTIONS
    )
    assert result.layout_signature == expected


def test_the_signature_is_the_last_header_like_line_before_the_first_transaction() -> None:
    result = read_statement(
        document(
            "Date Description Amount",
            "Summary of account details",
            "Posted Details Debit Credit",
            "2026-11-01  EXAMPLE SHOP  5.00",
            "Date Description Amount",
        ),
        OPTIONS,
    )
    assert result.layout_signature == "posted details debit credit"


def test_no_header_row_gives_no_signature() -> None:
    result = read_statement(document("EXAMPLE CARD", "2026-11-01  EXAMPLE SHOP  5.00"), OPTIONS)
    assert result.layout_signature is None


def test_one_header_word_is_not_a_header() -> None:
    result = read_statement(document("Amount owing", "2026-11-01  EXAMPLE SHOP  5.00"), OPTIONS)
    assert result.layout_signature is None


def test_a_table_row_supplies_the_header_when_no_text_line_does() -> None:
    table = [[["Date", "", "Description"], ["  Amount ", "Balance", ""]], [["Date", "Amount"]]]
    result = read_statement(
        document("EXAMPLE CARD", "2026-11-01  EXAMPLE SHOP  5.00", tables=table), OPTIONS
    )
    assert result.layout_signature == "date description"


def test_tables_never_supply_transactions() -> None:
    table = [[["2026-11-01", "EXAMPLE SHOP", "5.00"]]]
    result = read_statement(document("EXAMPLE CARD", tables=table), OPTIONS)
    assert result.transactions == []
