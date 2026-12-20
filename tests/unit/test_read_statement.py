"""PRD Feature 2 examples, read from hand-written documents (no PDF involved)."""

from datetime import date

import pytest

from spend_tracker.domain.statement_reader import (
    CreditNotation,
    DateChoice,
    LayoutOverride,
    ReaderOptions,
    read_statement,
)
from spend_tracker.domain.transaction_type import TransactionType
from tests.support import statements
from tests.support.documents import document, pages

PERIOD = "Statement period  01 Nov 2026 to 30 Nov 2026"


def options(
    currency: str = "AUD", date_format: str = "DD/MM/YYYY", override: LayoutOverride | None = None
) -> ReaderOptions:
    return ReaderOptions(date_format=date_format, currency=currency, layout_override=override)


def test_layout_a_example() -> None:
    result = read_statement(
        document(PERIOD, statements.LAYOUT_A_HEADER, *statements.LAYOUT_A_LINES), options()
    )
    rows = [(t.date, t.amount_minor, t.type) for t in result.transactions]
    purchase = TransactionType.PURCHASE
    assert rows == [
        (date(2026, 11, 1), 200, purchase),
        (date(2026, 11, 1), 5535, purchase),
        (date(2026, 11, 1), 1300, purchase),
        (date(2026, 11, 1), 3800, purchase),
        (date(2026, 10, 31), 8425, purchase),
        (date(2026, 11, 4), 1500, TransactionType.REFUND),
        (date(2026, 11, 10), 100000, TransactionType.REPAYMENT),
    ]
    assert [t.alternate_date for t in result.transactions][:2] == [date(2026, 11, 3)] * 2
    assert sum("PROVIDORE" in t.description for t in result.transactions) == 2
    assert result.interpretation.balance_column_found
    assert result.interpretation.two_dates_seen
    assert result.interpretation.credit_notations == (CreditNotation.CR,)
    assert result.interpretation.date_column is DateChoice.EARLIER
    assert result.unreadable == []
    assert result.transactions[0].description == "EXAMPLE CARAVAN PARK BRIGHTVALE"
    assert result.layout_signature == "processed transaction card description amount balance"


def test_layout_b_example_uses_the_period_for_the_year() -> None:
    result = read_statement(
        document(PERIOD, statements.LAYOUT_B_HEADER, *statements.LAYOUT_B_LINES), options()
    )
    assert [(t.date, t.type, t.amount_minor) for t in result.transactions] == [
        (date(2026, 11, 1), TransactionType.PURCHASE, 550),
        (date(2026, 11, 2), TransactionType.PURCHASE, 7210),
        (date(2026, 11, 3), TransactionType.REFUND, 2000),
        (date(2026, 11, 5), TransactionType.REPAYMENT, 50000),
    ]
    assert not result.interpretation.balance_column_found
    assert not result.interpretation.two_dates_seen
    assert result.interpretation.credit_notations == (CreditNotation.LEADING_MINUS,)


def test_layout_c_example_has_no_period() -> None:
    result = read_statement(
        document(statements.LAYOUT_C_HEADER, *statements.LAYOUT_C_LINES), options()
    )
    assert [(t.date, t.type, t.amount_minor) for t in result.transactions] == [
        (date(2026, 11, 1), TransactionType.PURCHASE, 1699),
        (date(2026, 11, 4), TransactionType.REFUND, 4200),
    ]
    assert result.period is None
    assert result.interpretation.credit_notations == (CreditNotation.PARENTHESES,)


def test_foreign_amount_is_ignored_and_the_last_amount_is_the_balance() -> None:
    line = "06/11/2026  04/11/2026  0000  EXAMPLE APP STORE USD 10.00   $15.40   $1,207.25"
    result = read_statement(document(line), options())
    [transaction] = result.transactions
    assert transaction.date == date(2026, 11, 4)
    assert transaction.amount_minor == 1540
    assert transaction.type is TransactionType.PURCHASE
    assert transaction.description == "EXAMPLE APP STORE"
    assert result.interpretation.balance_column_found


@pytest.mark.parametrize(
    ("date_format", "expected"),
    [("MM/DD/YYYY", date(2026, 3, 4)), ("DD/MM/YYYY", date(2026, 4, 3))],
)
def test_numeric_dates_follow_the_users_order(date_format: str, expected: date) -> None:
    result = read_statement(
        document("03/04/2026  EXAMPLE CAFE  5.50"), options(date_format=date_format)
    )
    assert [t.date for t in result.transactions] == [expected]


def test_a_later_date_column_override_swaps_the_dates() -> None:
    line = "03/11/2026  01/11/2026  0000  EXAMPLE CARAVAN PARK  $2.00  $1,002.00"
    result = read_statement(
        document(line), options(override=LayoutOverride(date_choice=DateChoice.LATER))
    )
    [transaction] = result.transactions
    assert transaction.date == date(2026, 11, 3)
    assert transaction.alternate_date == date(2026, 11, 1)
    assert result.interpretation.date_column is DateChoice.LATER


def test_a_single_date_ignores_the_date_choice() -> None:
    result = read_statement(
        document("2026-11-01  EXAMPLE SHOP  5.00"),
        options(override=LayoutOverride(date_choice=DateChoice.LATER)),
    )
    assert result.transactions[0].alternate_date is None


def test_no_balance_column_override_makes_two_amount_lines_unreadable() -> None:
    lines = ["03/11/2026  EXAMPLE SHOP  $2.00  $1,002.00", "04/11/2026  EXAMPLE CAFE  $3.00"]
    result = read_statement(
        document(*lines), options(override=LayoutOverride(has_balance_column=False))
    )
    assert [t.amount_minor for t in result.transactions] == [300]
    assert [u.text for u in result.unreadable] == [" ".join(lines[0].split())]
    assert not result.interpretation.balance_column_found


@pytest.mark.parametrize("with_balance", [True, False])
def test_a_one_amount_line_is_the_amount_with_or_without_a_balance_column(
    with_balance: bool,
) -> None:
    lines = ["03/11/2026  EXAMPLE SHOP  $9.00"]
    if with_balance:
        lines += [
            "04/11/2026  EXAMPLE CAFE  $3.00  $12.00",
            "05/11/2026  EXAMPLE FUEL  $4.00  $16.00",
        ]
    result = read_statement(document(*lines), options())
    assert result.transactions[0].amount_minor == 900
    assert result.interpretation.balance_column_found is with_balance


def test_three_amounts_take_the_first_and_ignore_the_rest() -> None:
    result = read_statement(document("03/11/2026  EXAMPLE SHOP  $9.00  $1.00  $20.00"), options())
    assert result.transactions[0].amount_minor == 900


@pytest.mark.parametrize(
    "line",
    [
        "Processed  Transaction  Card  Description  Amount  Balance",
        "Interest is charged on the closing balance.",
        "Page 1 of 3",
        "Total purchases    $1,195.20",
        "EXAMPLE CARD STATEMENT",
        "Closing balance   $1,177.60",
        "Please pay by 25 Nov 2026 to avoid fees",
    ],
)
def test_lines_that_do_not_start_with_a_date_are_ignored_silently(line: str) -> None:
    result = read_statement(document(line), options())
    assert result.transactions == []
    assert result.unreadable == []


@pytest.mark.parametrize(
    "line",
    [
        "03/11/2026  EXAMPLE SHOP with no amount",
        "31/02/2026  EXAMPLE SHOP  5.00",
        "03 Nov  EXAMPLE SHOP  5.00",
        "03/11/2026  5.00",
        "03/11/2026",
    ],
)
def test_dated_lines_that_cannot_be_read_are_listed_with_their_page(line: str) -> None:
    result = read_statement(document("Header", line), options())
    assert result.transactions == []
    assert [(u.page_number, u.text) for u in result.unreadable] == [(1, " ".join(line.split()))]


def test_unreadable_lines_carry_the_page_number_and_collapsed_text() -> None:
    result = read_statement(pages(["ok line"], ["03/11/2026   bad    line"]), options())
    assert [(u.page_number, u.text) for u in result.unreadable] == [(2, "03/11/2026 bad line")]


def test_a_period_on_page_one_resolves_a_year_less_date_on_page_two() -> None:
    result = read_statement(pages([PERIOD], ["02 Nov  EXAMPLE SHOP  5.00"]), options())
    assert result.transactions[0].date == date(2026, 11, 2)


def test_description_is_whitespace_collapsed_but_otherwise_as_printed() -> None:
    result = read_statement(document("2026-11-01  SQ *EXAMPLE   Wine  Cellars  5.00"), options())
    assert result.transactions[0].description == "SQ *EXAMPLE Wine Cellars"


def test_unknown_options_are_rejected() -> None:
    with pytest.raises(ValueError, match="date format"):
        read_statement(document(), ReaderOptions(date_format="YY", currency="AUD"))
    with pytest.raises(KeyError):
        read_statement(document(), ReaderOptions(date_format="DD/MM/YYYY", currency="XXX"))
