"""Line rules of the statement reader: card digits and descriptions."""

import pytest

from spend_tracker.domain.statement_reader import ReaderOptions, read_statement
from tests.support.documents import document


def read(line: str, currency: str = "AUD") -> tuple[int, str] | None:
    options = ReaderOptions(date_format="DD/MM/YYYY", currency=currency)
    result = read_statement(document(line), options)
    if not result.transactions:
        return None
    return result.transactions[0].amount_minor, result.transactions[0].description


@pytest.mark.parametrize(
    "card",
    ["0000", "1234", "xxxx1234", "****1234", "XXXX1234"],
)
def test_card_digits_after_the_dates_are_dropped(card: str) -> None:
    assert read(f"03/11/2026  01/11/2026  {card}  EXAMPLE SHOP  $2.00") == (200, "EXAMPLE SHOP")


def test_card_digits_after_a_single_date_are_dropped() -> None:
    assert read("2026-11-01  0000  EXAMPLE SHOP  2.00") == (200, "EXAMPLE SHOP")


def test_a_four_digit_number_that_is_all_that_is_left_is_not_dropped() -> None:
    # For a zero-decimal user the number is the amount; it must not be eaten as card digits.
    assert read("2026-11-01  EXAMPLE SHOP  1234", "JPY") == (123400, "EXAMPLE SHOP")
    assert read("2026-11-01  1234", "JPY") is None  # no description, so unreadable


def test_four_digits_inside_the_description_are_kept() -> None:
    assert read("2026-11-01  EXAMPLE SHOP 1234 NORTH  5.00") == (500, "EXAMPLE SHOP 1234 NORTH")


def test_five_digit_numbers_are_not_card_digits() -> None:
    assert read("2026-11-01  12345  EXAMPLE SHOP  5.00") == (500, "12345 EXAMPLE SHOP")


def test_a_line_with_no_description_is_unreadable() -> None:
    assert read("2026-11-01  $5.00") is None
    assert read("2026-11-01  0000  $5.00") is None


def test_a_foreign_amount_leading_the_description_position_is_not_in_it() -> None:
    assert read("2026-11-01  EXAMPLE APP STORE USD 10.00  $15.40") == (1540, "EXAMPLE APP STORE")


def test_a_description_may_hold_digits_and_punctuation() -> None:
    assert read("2026-11-01  SQ *EXAMPLE CAFE #12 (NORTH)  $4.50") == (
        450,
        "SQ *EXAMPLE CAFE #12 (NORTH)",
    )
