"""The pure insights framework: ranking, the total, fee keywords, tips and the history switch."""

import datetime as dt
from collections.abc import Callable

import pytest

from spend_tracker.domain.insights import (
    FeeCharge,
    FeeKind,
    InsightKind,
    Recommendation,
    enough_history,
    fee_kinds,
    fees_recommendation,
    rank,
    total_saving,
)
from spend_tracker.domain.thresholds import FEE_KEYWORDS

DAY = dt.date(2026, 11, 15)


def _rec(
    saving: int | None, *, kind: InsightKind = InsightKind.CREEP, key: str = "a"
) -> Recommendation:
    return Recommendation(kind, key, "title", "detail", (), saving, ())


def _charge(description: str, amount: int = 1000, *, in_category: bool = False) -> FeeCharge:
    return FeeCharge(1, DAY, description, amount, in_category)


def test_the_prd_example_is_ranked_by_saving_and_totals_a_year() -> None:
    items = [_rec(2400, key="c"), _rec(108000, key="a"), _rec(66000, key="b")]
    assert [item.saving_minor for item in rank(items)] == [108000, 66000, 2400]
    assert total_saving(items) == 176400


def test_entries_without_a_saving_come_last_and_add_nothing() -> None:
    items = [_rec(None, key="a"), _rec(500, key="b")]
    assert [item.key for item in rank(items)] == ["b", "a"]
    assert total_saving(items) == 500


def test_ties_are_ordered_by_kind_then_key() -> None:
    items = [
        _rec(100, kind=InsightKind.FEES, key="b"),
        _rec(100, kind=InsightKind.CREEP, key="z"),
        _rec(100, kind=InsightKind.FEES, key="a"),
    ]
    assert [(item.kind, item.key) for item in rank(items)] == [
        (InsightKind.CREEP, "z"),
        (InsightKind.FEES, "a"),
        (InsightKind.FEES, "b"),
    ]


def test_nothing_ranked_totals_zero() -> None:
    assert rank([]) == []
    assert total_saving([]) == 0


@pytest.mark.parametrize("keyword", FEE_KEYWORDS)
@pytest.mark.parametrize("change", [str.upper, str.lower, str.title])
def test_every_fee_keyword_matches_in_any_case(keyword: str, change: Callable[[str], str]) -> None:
    assert fee_kinds(f"EXAMPLE {change(keyword)} 12") != set()


def test_a_description_without_a_keyword_has_no_fee_kind() -> None:
    assert fee_kinds("EXAMPLE CAFE 12") == set()


@pytest.mark.parametrize(
    ("description", "kinds"),
    [
        ("INTEREST CHARGED", {FeeKind.INTEREST}),
        ("FOREIGN TRANSACTION FEE", {FeeKind.FOREIGN}),
        ("INTL TRANSACTION FEE", {FeeKind.FOREIGN}),
        ("LATE FEE", {FeeKind.OTHER}),
        ("OVERLIMIT FEE", {FeeKind.OTHER}),
        ("CASH ADVANCE FEE", {FeeKind.OTHER}),
        ("CASH ADVANCE INTEREST", {FeeKind.OTHER, FeeKind.INTEREST}),
    ],
)
def test_keywords_name_a_kind_of_fee(description: str, kinds: set[FeeKind]) -> None:
    assert fee_kinds(description) == kinds


def test_interest_gives_the_pay_in_full_tip() -> None:
    result = fees_recommendation([_charge("INTEREST CHARGED", 4218)], 4218)
    assert result is not None
    assert "in full" in result.detail
    assert result.saving_minor == 4218
    assert result.amounts == (("month_total", 4218), ("saving", 4218))
    assert result.kind == InsightKind.FEES


def test_foreign_fees_give_the_no_foreign_fee_card_tip() -> None:
    result = fees_recommendation([_charge("FOREIGN TRANSACTION FEE")], 1000)
    assert result is not None
    assert "no foreign transaction fee" in result.detail
    assert "in full" not in result.detail


@pytest.mark.parametrize("description", ["LATE FEE", "OVERLIMIT FEE", "CASH ADVANCE"])
def test_other_fees_give_the_general_tip(description: str) -> None:
    result = fees_recommendation([_charge(description)], 1000)
    assert result is not None
    assert "on time" in result.detail
    assert "in full" not in result.detail


def test_a_category_only_match_gives_the_general_tip() -> None:
    result = fees_recommendation([_charge("EXAMPLE ANNUAL CHARGE", in_category=True)], 1000)
    assert result is not None
    assert "on time" in result.detail


def test_several_kinds_show_each_tip_once() -> None:
    charges = [
        _charge("INTEREST CHARGED"),
        _charge("INTEREST ON PURCHASES"),
        _charge("FOREIGN TRANSACTION FEE"),
        _charge("LATE FEE"),
    ]
    result = fees_recommendation(charges, 5000)
    assert result is not None
    assert result.detail.count("in full") == 1
    assert result.detail.count("no foreign transaction fee") == 1
    assert result.detail.count("on time") == 1
    assert result.amounts[0] == ("month_total", 4000)


@pytest.mark.parametrize("window_total", [0, -500])
def test_no_recommendation_when_the_year_total_is_not_positive(window_total: int) -> None:
    assert fees_recommendation([_charge("INTEREST CHARGED")], window_total) is None


def test_no_recommendation_without_charges() -> None:
    assert fees_recommendation([], 5000) is None


@pytest.mark.parametrize(
    ("months", "enough"), [(0, False), (1, False), (2, False), (3, True), (9, True)]
)
def test_history_needs_three_months(months: int, enough: bool) -> None:
    assert enough_history(months) is enough
