"""Amount rules of the statement reader: notations, foreign amounts, zero-decimal currencies."""

import pytest

from spend_tracker.domain.statement_reader import (
    CreditNotation,
    ReaderOptions,
    read_statement,
)
from spend_tracker.domain.statement_reader.amounts import find_money_tokens, to_minor
from spend_tracker.domain.transaction_type import TransactionType
from tests.support.documents import document


def read_one(line: str, currency: str = "AUD") -> tuple[int, TransactionType, str] | None:
    options = ReaderOptions(date_format="DD/MM/YYYY", currency=currency)
    result = read_statement(document(f"2026-11-01  {line}"), options)
    if not result.transactions:
        return None
    t = result.transactions[0]
    return t.amount_minor, t.type, t.description


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("5.50", 550),
        ("$5.50", 550),
        ("5.5", 550),
        ("1,234.56", 123456),
        ("$1,000.00", 100000),
        ("0.99", 99),
        ("12,345,678.90", 1234567890),
    ],
)
def test_amount_values(amount: str, expected: int) -> None:
    assert read_one(f"EXAMPLE SHOP  {amount}") == (
        expected,
        TransactionType.PURCHASE,
        "EXAMPLE SHOP",
    )


@pytest.mark.parametrize(
    ("amount", "notation"),
    [
        ("$15.00 CR", CreditNotation.CR),
        ("15.00CR", CreditNotation.CR),
        ("-$15.00", CreditNotation.LEADING_MINUS),
        ("-15.00", CreditNotation.LEADING_MINUS),
        ("$-15.00", CreditNotation.LEADING_MINUS),
        ("\u2212$15.00", CreditNotation.LEADING_MINUS),
        ("15.00-", CreditNotation.TRAILING_MINUS),
        ("($15.00)", CreditNotation.PARENTHESES),
        ("(15.00)", CreditNotation.PARENTHESES),
    ],
)
def test_credit_notations(amount: str, notation: CreditNotation) -> None:
    line = f"2026-11-01  EXAMPLE ONLINE MARKETPLACE  {amount}"
    result = read_statement(document(line), ReaderOptions(date_format="DD/MM/YYYY", currency="AUD"))
    [transaction] = result.transactions
    assert (transaction.amount_minor, transaction.type) == (1500, TransactionType.REFUND)
    assert result.interpretation.credit_notations == (notation,)


def test_a_dash_with_spaces_is_not_a_credit_marker() -> None:
    assert read_one("PAYMENT - THANK YOU  $15.00") == (
        1500,
        TransactionType.PURCHASE,
        "PAYMENT - THANK YOU",
    )
    assert read_one("EXAMPLE SHOP - 15.00") == (1500, TransactionType.PURCHASE, "EXAMPLE SHOP -")


def test_a_balance_cr_does_not_make_the_transaction_a_credit() -> None:
    assert read_one("EXAMPLE SHOP  $15.00  $100.00 CR") == (
        1500,
        TransactionType.PURCHASE,
        "EXAMPLE SHOP",
    )


@pytest.mark.parametrize(
    ("description", "credit_type"),
    [
        ("PAYMENT RECEIVED", TransactionType.REPAYMENT),
        ("payment thank you", TransactionType.REPAYMENT),
        ("EXAMPLE ONLINE MARKETPLACE", TransactionType.REFUND),
    ],
)
def test_credits_are_repayments_only_when_the_description_says_payment(
    description: str, credit_type: TransactionType
) -> None:
    assert read_one(f"{description}  $15.00 CR") == (1500, credit_type, description)


@pytest.mark.parametrize(
    ("line", "currency", "expected"),
    [
        # Own symbol, own code, bare dollar sign: kept.
        ("EXAMPLE SHOP  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  AUD 15.40", "AUD", 1540),
        ("EXAMPLE SHOP  15.40 AUD", "AUD", 1540),
        ("EXAMPLE SHOP  USD 10.00", "USD", 1000),
        ("EXAMPLE SHOP  $15.40", "EUR", 1540),
        # Foreign symbols and codes: ignored.
        ("EXAMPLE SHOP  \u20ac10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  \u00a310.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  10.00 EUR  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  USD 10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  S$10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  HK$10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  NT$10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  R$10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  MX$10.00  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  10.00 USD  $15.40", "AUD", 1540),
        ("EXAMPLE SHOP  USD 10.00  AUD 15.40", "AUD", 1540),
        ("EXAMPLE SHOP  10.00 ARS  $15.40", "AUD", 1540),
        # The user's own symbols are kept even when they are long.
        ("EXAMPLE SHOP  S$10.00", "SGD", 1000),
        ("EXAMPLE SHOP  kr 10.00", "SEK", 1000),
    ],
)
def test_foreign_amounts_are_ignored(line: str, currency: str, expected: int) -> None:
    result = read_one(line, currency)
    assert result is not None
    assert result[0] == expected


def test_a_line_with_only_a_foreign_amount_is_unreadable() -> None:
    assert read_one("EXAMPLE SHOP  \u20ac10.00") is None


@pytest.mark.parametrize(
    ("line", "currency", "expected"),
    [
        ("EXAMPLE SHOP  \u00a51,235", "JPY", 123500),
        ("EXAMPLE SHOP  1,235", "JPY", 123500),
        ("EXAMPLE SHOP  1235", "JPY", 123500),
        ("EXAMPLE SHOP  1,235  98,000", "JPY", 123500),
        ("EXAMPLE SHOP  \u20a9 5,000", "KRW", 500000),
    ],
)
def test_zero_decimal_currencies_read_whole_numbers(
    line: str, currency: str, expected: int
) -> None:
    result = read_one(line, currency)
    assert result is not None
    assert result[0] == expected


def test_a_yen_amount_is_ignored_for_an_aud_user() -> None:
    assert read_one("EXAMPLE SHOP  \u00a51,235  $15.40") == (
        1540,
        TransactionType.PURCHASE,
        "EXAMPLE SHOP",
    )


def test_whole_numbers_are_not_amounts_for_a_two_decimal_currency() -> None:
    assert read_one("EXAMPLE STORE 1234  $15.40") == (
        1540,
        TransactionType.PURCHASE,
        "EXAMPLE STORE 1234",
    )
    assert read_one("EXAMPLE STORE 1234") is None


def test_a_store_number_is_not_an_amount_for_a_zero_decimal_currency() -> None:
    assert read_one("EXAMPLE STORE 1234 CAFE  1,235", "JPY") == (
        123500,
        TransactionType.PURCHASE,
        "EXAMPLE STORE 1234 CAFE",
    )


@pytest.mark.parametrize(
    "line",
    [
        "EXAMPLE SHOP TOKYO  1,235  98,000  1234",
        "EXAMPLE SHOP TOKYO  1,235  0042",
        "EXAMPLE SHOP TOKYO  0042  1,235",
    ],
)
def test_a_store_code_after_a_zero_decimal_amount_is_not_an_amount(line: str) -> None:
    result = read_one(line, "JPY")
    assert result is not None
    assert result[0] == 123500
    assert result[2].startswith("EXAMPLE SHOP TOKYO")


def test_at_most_two_trailing_whole_numbers_are_amounts_for_a_zero_decimal_currency() -> None:
    tokens = find_money_tokens("EXAMPLE SHOP  1,235  98,000  1234", "JPY")
    assert [t.amount_minor for t in tokens] == [123500, 9800000]


def test_a_whole_number_with_a_leading_zero_is_never_an_amount() -> None:
    assert find_money_tokens("EXAMPLE SHOP  0042", "JPY") == []
    assert [t.amount_minor for t in find_money_tokens("EXAMPLE SHOP  0042  1,235", "JPY")] == [
        123500
    ]


@pytest.mark.parametrize("text", ["5% OFF", "SAVE 12.5% TODAY", "NO NUMBERS"])
def test_percentages_and_words_are_not_amounts(text: str) -> None:
    assert find_money_tokens(text, "AUD") == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1.005", 101), ("1.004", 100), ("2.5", 250), ("0.125", 13)],
)
def test_to_minor_rounds_half_up(text: str, expected: int) -> None:
    assert to_minor(text) == expected


@pytest.mark.parametrize("text", ["EXAMPLE SHOP 5.505", "EXAMPLE 12,34"])
def test_malformed_numbers_are_not_amounts(text: str) -> None:
    assert find_money_tokens(text, "AUD") == []
