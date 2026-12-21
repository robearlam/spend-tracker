"""Budgets, pure: how a month stands against a budget, suggested amounts, typed amounts."""

import pytest

from spend_tracker.domain.budgets import (
    BudgetStatus,
    amount_text,
    parse_budget_minor,
    suggest_budget_minor,
)
from spend_tracker.domain.errors import BudgetAmountError
from spend_tracker.domain.thresholds import MAX_AMOUNT_MINOR


@pytest.mark.parametrize(
    ("three_month_total", "expected"),
    [
        (210_000, 63_000),  # PRD: a $700 average proposes $630
        (208_334, 63_000),  # an average of $625 after the cut rounds up to $630
        (208_333, 62_000),  # a hair under rounds down to $620
        (5_000, 2_000),  # exactly a half step ($5 of $10) rounds up
        (4_999, 1_000),
        (1_667, 1_000),  # just over half a step: $10
        (1_666, None),  # just under: rounds to $0, so no suggestion
        (500, None),  # a $5 total
        (0, None),
        (-4_000, None),  # refunds beat purchases
        (3_000_000, 900_000),  # JPY or AUD alike: money is hundredths, 1000 is a $10 / 10 yen step
    ],
)
def test_the_suggestion_is_ten_percent_below_the_average_rounded_to_ten(
    three_month_total: int, expected: int | None
) -> None:
    assert suggest_budget_minor(three_month_total) == expected


@pytest.mark.parametrize(
    ("spend", "over", "left", "percent", "is_over"),
    [
        (90_000, 0, 0, 100, False),  # exactly the budget: on track, the bar is full
        (90_001, 1, 0, 100, True),  # one minor unit more is over
        (150_000, 60_000, 0, 100, True),  # the bar stops at 100
        (30_000, 0, 60_000, 33, False),
        (89_999, 0, 1, 99, False),  # a cent under never rounds up to a full bar
        (0, 0, 90_000, 0, False),
        (-2_000, 0, 92_000, 0, False),  # refunds beat purchases: on track, an empty bar
    ],
)
def test_a_budget_status(spend: int, over: int, left: int, percent: int, is_over: bool) -> None:
    status = BudgetStatus(budget_minor=90_000, spend_minor=spend)
    assert (status.over_minor, status.left_minor, status.percent, status.is_over) == (
        over,
        left,
        percent,
        is_over,
    )


@pytest.mark.parametrize(
    ("minor", "text"),
    [
        (60_000, "600"),
        (60_050, "600.50"),
        (60_005, "600.05"),
        (1, "0.01"),
        (123_456_789, "1234567.89"),
    ],
)
def test_an_amount_is_written_the_way_it_is_typed(minor: int, text: str) -> None:
    assert amount_text(minor) == text
    assert parse_budget_minor(text) == minor


@pytest.mark.parametrize(
    ("typed", "minor"),
    [("600", 60_000), ("1,234.5", 123_450), (" 45.35 ", 4_535), ("9999999.99", 999_999_999)],
)
def test_a_typed_budget_is_parsed_like_a_transaction_amount(typed: str, minor: int) -> None:
    assert parse_budget_minor(typed) == minor


@pytest.mark.parametrize("typed", ["0", "0.00", "abc", "-5", "$5", "5.123", "", "1.2.3"])
def test_a_budget_that_is_not_a_positive_amount_is_refused(typed: str) -> None:
    with pytest.raises(BudgetAmountError) as caught:
        parse_budget_minor(typed)
    assert caught.value.message == "Enter an amount greater than zero"


@pytest.mark.parametrize("total", [MAX_AMOUNT_MINOR * 4, MAX_AMOUNT_MINOR * 30, 10**15])
def test_a_suggestion_never_goes_above_the_largest_amount(total: int) -> None:
    suggested = suggest_budget_minor(total)
    assert suggested == MAX_AMOUNT_MINOR
    assert parse_budget_minor(amount_text(suggested)) == MAX_AMOUNT_MINOR


def test_a_budget_above_the_largest_amount_is_too_large() -> None:
    with pytest.raises(BudgetAmountError) as caught:
        parse_budget_minor("10000000.00")
    assert caught.value.message == "Amount is too large"
