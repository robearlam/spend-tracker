"""The pure history rules of Insights: category creep, frequent small purchases, biggest risers."""

import pytest

from spend_tracker.domain.insights import (
    AboveAverage,
    InsightKind,
    MonthPurchase,
    MonthSeries,
    _literal,
    biggest_risers,
    category_creep,
    creep_recommendation,
    frequent_small_purchases,
    monthly_average,
    riser_recommendation,
    small_purchases_recommendation,
)
from spend_tracker.web.formatting import insight_text


def _series(
    month: int, history: list[int], key: str = "1", name: str = "Eating Out & Takeaway"
) -> MonthSeries:
    return MonthSeries(key, name, month, tuple(history))


def _text(text: str, amounts: tuple[tuple[str, int], ...]) -> str:
    return insight_text(text, amounts, "USD")


@pytest.mark.parametrize(
    ("month", "flagged"),
    [(24000, False), (23800, False), (24001, True)],
)
def test_creep_needs_strictly_more_than_twenty_percent(month: int, flagged: bool) -> None:
    assert bool(category_creep([_series(month, [20000] * 12)])) is flagged


@pytest.mark.parametrize(("month", "flagged"), [(6999, False), (7000, True)])
def test_creep_needs_at_least_twenty_dollars_over(month: int, flagged: bool) -> None:
    assert bool(category_creep([_series(month, [5000] * 12)])) is flagged


def test_the_prd_example() -> None:
    history = [15000 if index % 2 == 0 else 25000 for index in range(12)]
    [found] = category_creep([_series(29000, history)])
    assert (found.average_minor, found.excess_minor, found.percent) == (20000, 9000, 45)
    recommendation = creep_recommendation(found, [1, 2])
    assert recommendation.kind == InsightKind.CREEP
    assert recommendation.saving_minor == 108000
    assert (
        _text(recommendation.title, recommendation.amounts)
        == "Eating Out & Takeaway is $90 (45%) above your 12-month average"
    )
    assert (
        _text(recommendation.detail, recommendation.amounts)
        == "$290.00 this month \u00b7 average $200.00"
    )


def test_a_shorter_history_averages_over_its_own_months() -> None:
    [found] = category_creep([_series(30000, [20000, 20000, 20000])])
    assert found.average_minor == 20000


def test_an_empty_history_averages_zero_and_flags_nothing() -> None:
    assert monthly_average([]) == 0
    assert category_creep([_series(30000, [])]) == []


def test_a_negative_history_month_counts_as_zero() -> None:
    assert monthly_average([-5000, 20000, 20000]) == 13333


@pytest.mark.parametrize("month", [0, -5000])
def test_a_month_that_is_not_positive_is_never_creep(month: int) -> None:
    assert category_creep([_series(month, [20000] * 12)]) == []


def test_creep_needs_a_positive_average() -> None:
    assert category_creep([_series(30000, [0] * 12)]) == []


def test_creep_lists_the_biggest_excess_first() -> None:
    found = category_creep(
        [_series(30000, [10000] * 3, "1", "A"), _series(50000, [10000] * 3, "2", "B")]
    )
    assert [each.name for each in found] == ["B", "A"]


def _purchases(
    count: int, amount: int = 550, merchant: str = "EXAMPLE CAFE"
) -> list[MonthPurchase]:
    return [MonthPurchase(index, merchant, amount) for index in range(count)]


@pytest.mark.parametrize(("count", "expected"), [(7, 0), (8, 1), (9, 1)])
def test_small_purchases_need_eight(count: int, expected: int) -> None:
    found = frequent_small_purchases(_purchases(count))
    assert len(found) == expected
    if expected:
        assert found[0].count == count


def test_exactly_twenty_five_dollars_is_not_small() -> None:
    assert frequent_small_purchases(_purchases(8, 2500)) == []
    mixed = [*_purchases(7, 2499), MonthPurchase(99, "EXAMPLE CAFE", 2500)]
    assert frequent_small_purchases(mixed) == []


def test_small_purchases_prd_example() -> None:
    [found] = frequent_small_purchases(_purchases(20))
    recommendation = small_purchases_recommendation(found)
    assert (found.total_minor, recommendation.saving_minor) == (11000, 66000)
    assert (
        _text(recommendation.title, recommendation.amounts)
        == "20 purchases at EXAMPLE CAFE this month ($110)"
    )
    assert (
        _text(recommendation.detail, recommendation.amounts)
        == "Halving that would save about $660/year"
    )
    assert recommendation.transaction_ids == tuple(range(20))


def test_an_odd_total_stays_exact() -> None:
    [found] = frequent_small_purchases(_purchases(8, 333))
    assert small_purchases_recommendation(found).saving_minor == 2664 * 6 == 15984


def _riser(name: str, month: int, history: int = 10000) -> MonthSeries:
    return _series(month, [history] * 3, name, name)


def test_only_the_three_biggest_risers_are_kept_ties_by_name() -> None:
    found = biggest_risers(
        [
            _riser("E", 14000),
            _riser("D", 16000),
            _riser("C", 16000),
            _riser("B", 20000),
            _riser("A", 15000),
        ],
        set(),
    )
    assert [each.name for each in found] == ["B", "C", "D"]


@pytest.mark.parametrize(("month", "included"), [(12999, False), (13000, True)])
def test_a_riser_needs_thirty_dollars_more(month: int, included: bool) -> None:
    found = biggest_risers([_riser("EXAMPLE SHOP", month)], set())
    assert bool(found) is included
    if included:
        assert riser_recommendation(found[0], [4]).saving_minor == 36000


def test_skipped_merchants_and_merchants_without_history_are_not_risers() -> None:
    found = biggest_risers(
        [_riser("A", 30000), _riser("B", 20000), _riser("NEW", 50000, history=0)], {"A"}
    )
    assert [each.name for each in found] == ["B"]


def test_riser_wording() -> None:
    found = AboveAverage("EXAMPLE BOOKSHOP", "EXAMPLE BOOKSHOP", 16000, 10000, 6000, 60)
    recommendation = riser_recommendation(found, [1])
    assert recommendation.kind == InsightKind.RISERS
    assert (
        _text(recommendation.title, recommendation.amounts)
        == "You spent $60 more at EXAMPLE BOOKSHOP than your 12-month average"
    )
    assert recommendation.saving_minor == 72000


def test_braces_in_a_name_come_out_unchanged() -> None:
    assert _literal("A {b}") == "A {{b}}"
    found = AboveAverage("1", "A {b}", 30000, 10000, 20000, 200)
    recommendation = creep_recommendation(found, [])
    assert _text(recommendation.title, recommendation.amounts).startswith("A {b} is $200 (200%)")
