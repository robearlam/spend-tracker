"""Recurring-charge helpers of the domain layer (PRD Feature 5)."""

from datetime import date

import pytest

from spend_tracker.domain.recurring import (
    group_by_month,
    is_price_change,
    latest_recurring_amount,
    percent_change,
    similar_amount,
)


@pytest.mark.parametrize(
    ("new", "earlier", "similar"),
    [
        (1100, 1000, True),  # exactly 10%
        (900, 1000, True),
        (1101, 1000, False),  # 10.1%
        (899, 1000, False),
        (1000, 1000, True),
        (0, 0, True),
        (100, 0, False),
    ],
)
def test_similar_amount_at_ten_percent(new: int, earlier: int, similar: bool) -> None:
    assert similar_amount(new, earlier, 10) is similar
    assert is_price_change(new, earlier) is (not similar)


@pytest.mark.parametrize(
    ("new", "earlier", "change"),
    [
        (1899, 1699, 12),
        (1500, 1699, -12),
        (1000, 1000, 0),
        (1005, 1000, 1),  # 0.5% rounds away from zero
        (995, 1000, -1),
        (1004, 1000, 0),
        (1104, 1000, 10),  # 10.4% shows as 10
    ],
)
def test_percent_change_rounds_half_away_from_zero(new: int, earlier: int, change: int) -> None:
    assert percent_change(new, earlier) == change


def test_percent_change_needs_a_positive_earlier_amount() -> None:
    with pytest.raises(ValueError, match="positive"):
        percent_change(100, 0)


def _charges(*days: date, amount: int = 1699) -> list[tuple[date, int]]:
    return [(day, amount + index) for index, day in enumerate(days)]


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        ([date(2026, month, 5) for month in range(1, 7)], 1704),
        ([date(2026, 1, 5), date(2026, 2, 5)], None),  # only two charges
        ([date(2026, 1, 5), date(2026, 2, 5), date(2026, 3, 18)], None),  # a 41-day gap
        ([date(2026, 1, 5), date(2026, 1, 20), date(2026, 2, 5)], None),  # same month
        ([date(2025, 12, 5), date(2026, 1, 5), date(2026, 2, 5)], 1701),  # year boundary
        ([date(2026, 1, 1), date(2026, 1, 26), date(2026, 3, 2)], 1701),  # 25 and 35 days
        ([date(2026, 1, 1), date(2026, 1, 25), date(2026, 2, 25)], None),  # 24 days
        ([date(2026, 1, 1), date(2026, 2, 6), date(2026, 3, 8)], None),  # 36 days
        ([date(2025, 3, 1), date(2025, 9, 1), date(2025, 10, 1), date(2025, 11, 1)], 1702),
        ([], None),
    ],
)
def test_latest_recurring_amount(days: list[date], expected: int | None) -> None:
    assert latest_recurring_amount(_charges(*days)) == expected


def test_group_by_month_keeps_input_order_and_splits_years() -> None:
    grouped = group_by_month(
        [
            (date(2025, 12, 31), 3),
            (date(2026, 1, 1), 1),
            (date(2026, 1, 20), 2),
        ]
    )

    assert grouped == {(2025, 12): [3], (2026, 1): [1, 2]}
