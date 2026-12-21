"""Recurring-charge helpers of the domain layer (PRD Feature 5)."""

from datetime import date

import pytest

from spend_tracker.domain.months import months_between
from spend_tracker.domain.recurring import (
    Charge,
    find_price_rise,
    find_subscription,
    group_by_month,
    is_price_change,
    latest_recurring_amount,
    monthly_charges,
    percent_change,
    recurring_run,
    similar_amount,
    within_band,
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


def _series(prices: dict[str, int], *, first_id: int = 1, category_id: int = 7) -> list[Charge]:
    """One charge on the 5th of each month, ``{"2026-11": 1699}``."""
    return [
        Charge(
            first_id + number,
            date.fromisoformat(f"{month}-05"),
            "EXAMPLE STREAM",
            amount,
            category_id,
        )
        for number, (month, amount) in enumerate(prices.items())
    ]


def _flat(first: str, last: str, amount: int) -> dict[str, int]:
    return dict.fromkeys(months_between(first, last), amount)


WINDOW = ["2026-08", "2026-09", "2026-10", "2026-11"]


@pytest.mark.parametrize(
    ("low", "high", "inside"),
    [
        (1699, 1868, True),
        (1699, 1869, True),  # 10% is 169.9, rounded half up to 170
        (1699, 1870, False),
        (1699, 1699, True),
        (1699, 1698, False),  # never below the lowest
        (1000, 1100, True),
        (1000, 1101, False),
        (5, 6, True),  # allowance 0.5 rounds up to 1
        (4, 5, False),  # allowance 0.4 rounds down to 0
    ],
)
def test_the_band_is_ten_percent_of_the_lowest_rounded_half_up(
    low: int, high: int, inside: bool
) -> None:
    assert within_band(low, high, 10) is inside


def test_a_month_keeps_its_largest_charge_and_ties_go_to_the_lowest_id() -> None:
    small = Charge(3, date(2026, 11, 2), "A", 860, 1)  # within the band below 900
    large = Charge(5, date(2026, 11, 9), "B", 900, 1)
    twin = Charge(4, date(2026, 11, 20), "C", 900, 1)
    other = Charge(6, date(2026, 10, 1), "D", 100, 1)
    assert monthly_charges([small, large, twin, other]) == {"2026-11": twin, "2026-10": other}


def test_a_larger_one_off_beside_the_regular_charge_is_ignored() -> None:
    regular = Charge(3, date(2026, 11, 2), "A", 1699, 1)
    one_off = Charge(5, date(2026, 11, 9), "B", 6000, 1)
    twin = Charge(4, date(2026, 11, 12), "C", 1699, 1)
    assert monthly_charges([one_off, regular, twin]) == {"2026-11": regular}


def test_a_one_off_in_the_selected_month_does_not_change_the_subscription_cost() -> None:
    prices = _series(_flat("2026-08", "2026-11", 1699))
    one_off = Charge(99, date(2026, 11, 20), "EXAMPLE STREAM", 5000, 7)
    sub = find_subscription("EXAMPLE STREAM", [*prices, one_off], "2026-11", date(2026, 5, 5))
    assert sub is not None
    assert sub.monthly_minor == 1699


def test_a_spike_that_fell_back_is_not_a_price_rise() -> None:
    prices = {**_flat("2026-05", "2026-09", 1699), "2026-10": 4000, "2026-11": 1750}
    assert find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11") is None


def test_a_one_off_in_the_selected_month_is_not_a_price_rise() -> None:
    regular = _series(_flat("2026-05", "2026-11", 1699))
    one_off = Charge(99, date(2026, 11, 20), "EXAMPLE STREAM", 6000, 7)
    assert find_price_rise("EXAMPLE STREAM", [*regular, one_off], "2026-11") is None


def test_an_earlier_rise_is_still_found_behind_a_later_spike() -> None:
    prices = {
        **_flat("2026-03", "2026-05", 1699),
        **_flat("2026-06", "2026-08", 1899),
        "2026-09": 6000,
        **_flat("2026-10", "2026-11", 1899),
    }
    rise = find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11")
    assert rise is not None
    assert (rise.month, rise.before_minor, rise.now_minor) == ("2026-06", 1699, 1899)


def test_three_of_four_months_is_recurring() -> None:
    by_month = monthly_charges(_series({"2026-08": 1699, "2026-10": 1699, "2026-11": 1699}))
    run = recurring_run(by_month, WINDOW)
    assert run is not None
    assert [charge.amount_minor for charge in run] == [1699, 1699, 1699]


def test_two_of_four_months_is_not_recurring() -> None:
    by_month = monthly_charges(_series({"2026-09": 1699, "2026-11": 1699}))
    assert recurring_run(by_month, WINDOW) is None


def test_charges_outside_the_band_do_not_make_a_run() -> None:
    by_month = monthly_charges(_series({"2026-09": 1699, "2026-10": 1870, "2026-11": 2500}))
    assert recurring_run(by_month, WINDOW) is None


def test_a_different_price_in_the_fourth_month_does_not_break_the_run() -> None:
    prices = {"2026-08": 1699, "2026-09": 1699, "2026-10": 1699, "2026-11": 1899}
    run = recurring_run(monthly_charges(_series(prices)), WINDOW)
    assert run is not None
    assert [charge.amount_minor for charge in run] == [1699, 1699, 1699]


def test_the_largest_cluster_wins_and_a_tie_goes_to_the_later_one() -> None:
    prices = {"2026-08": 1000, "2026-09": 1000, "2026-10": 3000, "2026-11": 3000}
    assert recurring_run(monthly_charges(_series(prices)), WINDOW) is None  # 2 and 2
    prices = {"2026-08": 1000, "2026-09": 1000, "2026-10": 1000, "2026-11": 3000}
    run = recurring_run(monthly_charges(_series(prices)), WINDOW)
    assert run is not None
    assert len(run) == 3


def test_a_stopped_subscription_is_not_listed() -> None:
    charges = _series({"2026-07": 1699, "2026-08": 1699, "2026-09": 1699, "2026-10": 1699})
    assert find_subscription("EXAMPLE STREAM", charges, "2026-11", date(2026, 7, 5)) is None


def test_the_monthly_cost_is_the_selected_months_charge_and_the_annual_is_twelve_times() -> None:
    charges = _series({"2026-08": 1699, "2026-09": 1699, "2026-10": 1699, "2026-11": 1899})
    sub = find_subscription("EXAMPLE STREAM", charges, "2026-11", date(2026, 5, 5))
    assert sub is not None
    assert (sub.monthly_minor, sub.annual_minor) == (1899, 22788)
    assert sub.last_date == date(2026, 11, 5)
    assert sub.category_id == 7


@pytest.mark.parametrize(
    ("first_ever", "is_new"),
    [
        (date(2026, 11, 1), True),
        (date(2026, 10, 31), True),
        (date(2026, 9, 1), True),  # two months before the selected one
        (date(2026, 8, 31), False),  # three months before
        (date(2026, 8, 5), False),
    ],
)
def test_new_this_quarter_covers_the_selected_month_and_the_two_before(
    first_ever: date, is_new: bool
) -> None:
    charges = _series({"2026-09": 1699, "2026-10": 1699, "2026-11": 1699})
    sub = find_subscription("EXAMPLE STREAM", charges, "2026-11", first_ever)
    assert sub is not None
    assert sub.is_new is is_new


def test_the_prd_arithmetic_to_the_cent() -> None:
    annual: list[int] = []
    for number, price in enumerate([1699, 1399, 1200]):
        charges = _series(_flat("2026-08", "2026-11", price), first_id=number * 10 + 1)
        sub = find_subscription("M", charges, "2026-11", date(2026, 8, 5))
        assert sub is not None
        annual.append(sub.annual_minor)
    assert sum(annual[:2]) == 37176
    assert sum(annual) == 51576


def test_a_price_rise_gives_the_old_and_new_level() -> None:
    rise = find_price_rise(
        "EXAMPLE STREAM",
        _series({**_flat("2026-05", "2026-10", 1699), "2026-11": 1899}),
        "2026-11",
    )
    assert rise is not None
    assert (rise.month, rise.before_minor, rise.now_minor) == ("2026-11", 1699, 1899)
    assert (rise.increase_minor, rise.percent) == (200, 12)
    assert [charge.amount_minor for charge in rise.charges] == [1699, 1899]


def test_a_rise_eleven_months_back_is_reported_and_thirteen_is_not() -> None:
    inside = {**_flat("2025-06", "2025-11", 1699), **_flat("2025-12", "2026-11", 1899)}
    rise = find_price_rise("EXAMPLE STREAM", _series(inside), "2026-11")
    assert rise is not None
    assert rise.month == "2025-12"
    outside = {**_flat("2025-04", "2025-09", 1699), **_flat("2025-10", "2026-11", 1899)}
    assert find_price_rise("EXAMPLE STREAM", _series(outside), "2026-11") is None


def test_a_drop_back_to_the_old_price_is_not_a_rise() -> None:
    prices = {**_flat("2026-05", "2026-09", 1699), "2026-10": 1899, "2026-11": 1699}
    assert find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11") is None


def test_a_merchant_that_was_not_recurring_before_the_rise_has_none() -> None:
    prices = {"2026-09": 1699, "2026-10": 1899, "2026-11": 1899}
    assert find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11") is None


def test_the_newest_rise_is_the_one_reported() -> None:
    prices = {
        **_flat("2026-03", "2026-06", 1000),
        **_flat("2026-07", "2026-09", 1200),
        **_flat("2026-10", "2026-11", 1500),
    }
    rise = find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11")
    assert rise is not None
    assert (rise.month, rise.before_minor, rise.now_minor) == ("2026-10", 1200, 1500)


def test_no_rise_when_the_selected_month_has_no_charge() -> None:
    prices = {**_flat("2026-05", "2026-09", 1699), "2026-10": 1899}
    assert find_price_rise("EXAMPLE STREAM", _series(prices), "2026-11") is None
