"""The pure insights framework: ranking, the total, fee keywords, tips and the history switch."""

import datetime as dt
from collections.abc import Callable

import pytest

from spend_tracker.domain.insights import (
    FEES_KEY,
    FeeCharge,
    FeeKind,
    InsightKind,
    MerchantIncrease,
    MonthSeries,
    Recommendation,
    covered_merchants,
    enough_history,
    fee_kinds,
    fees_recommendation,
    history_note,
    merchant_increases,
    price_rise_recommendation,
    rank,
    subscriptions_recommendations,
    total_saving,
)
from spend_tracker.domain.recurring import Charge, PriceRise, Subscription
from spend_tracker.domain.thresholds import FEE_KEYWORDS
from spend_tracker.web.formatting import insight_text

DAY = dt.date(2026, 11, 15)


def _rec(
    saving: int | None, *, kind: InsightKind = InsightKind.CREEP, key: str = "a"
) -> Recommendation:
    return Recommendation(kind, key, "title", "detail", (), saving, ())


def _charge(description: str, amount: int = 1000) -> FeeCharge:
    return FeeCharge(1, DAY, description, amount)


def _series(merchant: str, month: int, *history: int) -> MonthSeries:
    return MonthSeries(merchant, merchant, month, history)


def test_merchant_increases_are_ordered_by_increase_then_name() -> None:
    found = merchant_increases(
        [
            _series("EXAMPLE CAFE", 6000, 5000),
            _series("EXAMPLE DINER", 22000, 10000),
            _series("EXAMPLE BISTRO", 1000, 0),
            _series("EXAMPLE ARCADE", 1000, 0),
        ]
    )
    assert [(each.merchant, each.month_minor, each.increase_minor) for each in found] == [
        ("EXAMPLE DINER", 22000, 12000),
        ("EXAMPLE ARCADE", 1000, 1000),
        ("EXAMPLE BISTRO", 1000, 1000),
        ("EXAMPLE CAFE", 6000, 1000),
    ]


def test_only_five_merchants_are_listed() -> None:
    series = [_series(f"EXAMPLE {index}", index * 100, 0) for index in range(1, 8)]
    assert [each.merchant for each in merchant_increases(series)] == [
        f"EXAMPLE {index}" for index in (7, 6, 5, 4, 3)
    ]


@pytest.mark.parametrize("month", [5000, 4999, 0, -100])
def test_a_merchant_at_or_below_its_average_is_left_out(month: int) -> None:
    assert merchant_increases([_series("EXAMPLE CAFE", month, 5000, 5000)]) == []


def test_the_average_includes_zero_months_and_counts_negative_months_as_zero() -> None:
    [found] = merchant_increases([_series("EXAMPLE CAFE", 5000, 9000, 0, -3000)])
    assert found == MerchantIncrease("EXAMPLE CAFE", 5000, 2000, False)


@pytest.mark.parametrize("history", [(), (0, 0), (-500, 0)])
def test_a_merchant_with_no_positive_earlier_spend_is_new(history: tuple[int, ...]) -> None:
    [found] = merchant_increases([_series("EXAMPLE CAFE", 5000, *history)])
    assert (found.increase_minor, found.is_new) == (5000, True)


def test_no_merchants_gives_no_increases() -> None:
    assert merchant_increases([]) == []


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
    result = fees_recommendation([_charge("EXAMPLE ANNUAL CHARGE")], 1000)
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


def test_the_history_note_names_the_minimum_months(monkeypatch: pytest.MonkeyPatch) -> None:
    assert history_note() == "Import at least 3 months of statements for recommendations"
    monkeypatch.setattr("spend_tracker.domain.insights.INSIGHTS_MIN_MONTHS", 5)
    assert history_note() == "Import at least 5 months of statements for recommendations"


def test_the_fees_recommendation_has_the_stable_key_fees() -> None:
    result = fees_recommendation([_charge("INTEREST CHARGED")], 1000)
    assert result is not None
    assert FEES_KEY == "fees"
    assert result.key == FEES_KEY


CATEGORIES = {1: "Subscriptions", 2: "Groceries", 3: "Other"}


def _sub(
    merchant: str,
    monthly: int,
    *,
    category: int = 1,
    new: bool = False,
    charge_id: int = 1,
) -> Subscription:
    latest = Charge(charge_id, DAY, merchant, monthly, category)
    return Subscription(merchant, category, monthly, monthly * 12, DAY, latest, new)


def _text(recommendation: Recommendation) -> str:
    """The title and detail with their amounts filled in, in whole dollars and cents."""
    return (
        insight_text(recommendation.title, recommendation.amounts, "USD")
        + " | "
        + insight_text(recommendation.detail, recommendation.amounts, "USD")
    )


def test_the_audit_has_no_saving_and_adds_the_prd_totals() -> None:
    [audit] = subscriptions_recommendations(
        [
            _sub("EXAMPLE FILMS", 1699, category=2),
            _sub("EXAMPLE TUNES", 1399, category=3, charge_id=2),
        ],
        CATEGORIES,
        {3},
    )
    assert audit.kind == InsightKind.SUBSCRIPTIONS
    assert audit.saving_minor is None
    assert audit.transaction_ids == (1, 2)
    assert _text(audit) == (
        "2 recurring payments cost $30.98/month | $371.76/year in total"
        " \u00b7 EXAMPLE FILMS, EXAMPLE TUNES"
    )


def test_one_recurring_payment_reads_in_the_singular() -> None:
    [audit] = subscriptions_recommendations([_sub("EXAMPLE FILMS", 1699)], CATEGORIES, {3})
    assert _text(audit).startswith("1 recurring payment costs $16.99/month")


def test_no_subscriptions_give_nothing() -> None:
    assert subscriptions_recommendations([], CATEGORIES, {3}) == []


def test_three_recurring_payments_in_a_category_are_called_out_with_their_annual_cost() -> None:
    subs = [
        _sub("EXAMPLE FILMS", 1699, charge_id=1),
        _sub("STREAM ONE", 1399, charge_id=2),
        _sub("STREAM TWO", 1200, charge_id=3),
    ]
    found = subscriptions_recommendations(subs, CATEGORIES, {3})
    [callout] = [each for each in found if each.key == "category:1"]
    assert callout.saving_minor == 51576
    assert _text(callout).startswith(
        "You have 3 recurring payments in Subscriptions costing $515.76/year"
    )


def test_one_recurring_payment_in_a_category_is_not_called_out() -> None:
    found = subscriptions_recommendations(
        [
            _sub("EXAMPLE FILMS", 1699, category=1),
            _sub("GROCER BOX", 3000, category=2, charge_id=2),
        ],
        CATEGORIES,
        {3},
    )
    assert [each.key for each in found] == ["audit"]


def test_the_other_category_is_never_called_out() -> None:
    found = subscriptions_recommendations(
        [_sub("A", 1000, category=3), _sub("B", 1000, category=3, charge_id=2)], CATEGORIES, {3}
    )
    assert [each.key for each in found] == ["audit"]


def test_a_new_subscription_gets_its_own_entry_unless_a_callout_holds_it() -> None:
    alone = subscriptions_recommendations(
        [_sub("NEWCO", 1000, category=2, new=True), _sub("OLDCO", 1000, charge_id=2)],
        CATEGORIES,
        {3},
    )
    [note] = [each for each in alone if each.key == "new:NEWCO"]
    assert note.saving_minor == 12000
    assert _text(note).startswith("NEWCO is new this quarter: $10.00/month")
    held = subscriptions_recommendations(
        [_sub("NEWCO", 1000, new=True), _sub("OLDCO", 1000, charge_id=2)], CATEGORIES, {3}
    )
    assert [each.key for each in held] == ["audit", "category:1"]


def test_merchants_in_a_callout_or_a_new_note_are_covered_and_a_lone_one_is_not() -> None:
    subs = [
        _sub("STREAM ONE", 1399, charge_id=1),
        _sub("STREAM TWO", 1200, charge_id=2, new=True),  # new, but inside the call-out
        _sub("NEWCO", 1000, category=2, new=True, charge_id=3),
        _sub("LONER", 900, category=3, charge_id=4),  # alone and not new: nothing covers it
    ]
    assert covered_merchants(subs, CATEGORIES, {3}) == {"STREAM ONE", "STREAM TWO", "NEWCO"}


def test_braces_in_a_merchant_name_show_unchanged() -> None:
    [audit] = subscriptions_recommendations([_sub("{ODD}", 1000)], CATEGORIES, {3})
    assert "{ODD}" in _text(audit)


def _rise(merchant: str = "EXAMPLE FILMS") -> PriceRise:
    before = Charge(1, DAY, merchant, 1699, 1)
    after = Charge(2, DAY, merchant, 1899, 1)
    return PriceRise(merchant, "2026-11", 1699, 1899, 200, 12, (before, after))


def test_a_price_rise_saves_twelve_times_the_increase() -> None:
    recommendation = price_rise_recommendation(_rise())
    assert recommendation.kind == InsightKind.PRICE_RISE
    assert recommendation.saving_minor == 2400
    assert recommendation.transaction_ids == (1, 2)
    assert _text(recommendation) == "EXAMPLE FILMS went up $2.00/month | $16.99 to $18.99 a month"


def test_a_mixed_list_is_ranked_by_saving_with_the_audit_last_and_a_matching_total() -> None:
    subs = [
        _sub("EXAMPLE FILMS", 1699, charge_id=1),
        _sub("STREAM ONE", 1399, charge_id=2),
    ]
    items = [
        *subscriptions_recommendations(subs, CATEGORIES, {3}),
        price_rise_recommendation(_rise("STREAM ONE")),
        _rec(108000, kind=InsightKind.CREEP, key="9"),
        _rec(66000, kind=InsightKind.SMALL_PURCHASES, key="CAFE"),
        _rec(72000, kind=InsightKind.RISERS, key="SHOP"),
        _rec(4218, kind=InsightKind.FEES, key="fees"),
    ]
    ranked = rank(items)
    savings = [each.saving_minor for each in ranked]
    assert ranked[-1].key == "audit"
    assert savings[-1] is None
    listed = [value for value in savings if value is not None]
    assert listed == sorted(listed, reverse=True)
    assert total_saving(ranked) == sum(listed)
    assert [each.kind for each in ranked[:3]] == [
        InsightKind.CREEP,
        InsightKind.RISERS,
        InsightKind.SMALL_PURCHASES,
    ]
