"""The dashboard's pure arithmetic: rounding, percentages, the average window and chart series."""

import pytest

from spend_tracker.domain.reports import (
    average_window,
    clamp_positive,
    divide_rounded,
    movers,
    percent_tenths,
    top_series,
    whole_percent,
)


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [
        (21000, 35000, 60),
        (21000, 15000, 140),
        (1, 200, 1),  # half a percent rounds away from zero
        (-1, 200, -1),
        (-8000, 20000, -40),
        (0, 100, 0),
        (500, 0, None),
        (500, -100, None),
    ],
)
def test_whole_percent(part: int, whole: int, expected: int | None) -> None:
    assert whole_percent(part, whole) == expected


@pytest.mark.parametrize(
    ("total", "count", "expected"),
    [
        (10, 4, 3),  # 2.5 rounds up
        (-10, 4, -3),  # -2.5 rounds away from zero
        (9, 4, 2),  # 2.25
        (-9, 4, -2),
        (11, 4, 3),  # 2.75
        (0, 3, 0),
        (7, 1, 7),
        (100, 3, 33),
        (200, 3, 67),
    ],
)
def test_divide_rounded_rounds_halves_away_from_zero(total: int, count: int, expected: int) -> None:
    assert divide_rounded(total, count) == expected


def test_divide_rounded_needs_a_positive_count() -> None:
    with pytest.raises(ValueError, match="positive"):
        divide_rounded(10, 0)


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [
        (23245, 318015, 73),  # 7.31% -> 7.3%
        (16200, 325000, 50),  # 4.98% -> 5.0%
        (-4000, 12000, -333),
        (1, 8, 125),  # 12.5% exactly
        (0, 100, 0),
        (5, 0, None),
        (5, -100, None),
    ],
)
def test_percent_tenths(part: int, whole: int, expected: int | None) -> None:
    assert percent_tenths(part, whole) == expected


def test_percent_tenths_rounds_a_half_tenth_away_from_zero() -> None:
    assert percent_tenths(1, 2000) == 1  # 0.05%
    assert percent_tenths(-1, 2000) == -1


@pytest.mark.parametrize(
    ("selected", "first", "expected_length", "expected_first", "expected_last"),
    [
        ("2026-11", "2026-09", 2, "2026-09", "2026-10"),  # fewer than 12 months of data
        ("2026-11", "2025-11", 12, "2025-11", "2026-10"),  # exactly 12
        ("2026-11", "2020-01", 12, "2025-11", "2026-10"),  # more than 12: capped
        ("2026-01", "2025-06", 7, "2025-06", "2025-12"),  # across a year end
    ],
)
def test_average_window(
    selected: str, first: str, expected_length: int, expected_first: str, expected_last: str
) -> None:
    window = average_window(selected, first)
    assert len(window) == expected_length
    assert (window[0], window[-1]) == (expected_first, expected_last)


def test_the_average_window_is_empty_for_the_first_month() -> None:
    assert average_window("2026-09", "2026-09") == []


def test_top_series_keeps_the_largest_positive_totals() -> None:
    totals = {1: 500, 2: 900, 3: -40, 4: 0, 5: 900, 6: 100, 7: 50}
    assert top_series(totals, limit=3) == [2, 5, 1]  # a tie goes to the lower id
    assert top_series(totals) == [2, 5, 1, 6, 7]
    assert top_series({1: -5, 2: 0}) == []


def test_top_series_ranks_merchant_names_and_breaks_ties_by_name() -> None:
    assert top_series({"BRAVO": 500, "ALPHA": 500, "CHARLIE": 900, "GONE": -1}, limit=3) == [
        "CHARLIE",
        "ALPHA",
        "BRAVO",
    ]


def test_movers_split_rises_from_falls_over_both_periods() -> None:
    risen, fallen = movers(
        {"ALPHA": 500, "BRAVO": 300, "SAME": 100, "BACK": 200},
        {"ALPHA": 200, "GONE": 400, "SAME": 100, "BACK": -50},
        limit=5,
    )

    assert [(m.name, m.before_minor, m.now_minor, m.change_minor, m.is_new) for m in risen] == [
        ("ALPHA", 200, 500, 300, False),
        ("BRAVO", 0, 300, 300, True),  # an equal change: by name
        ("BACK", -50, 200, 250, True),  # refunds only before is new too
    ]
    assert [(m.name, m.change_minor, m.is_new) for m in fallen] == [("GONE", -400, False)]


def test_movers_keeps_the_largest_changes_each_way() -> None:
    up = {f"UP {n}": n for n in range(1, 8)}
    down = {f"DOWN {n}": n for n in range(1, 8)}

    risen, fallen = movers(up, down, limit=5)

    assert [m.change_minor for m in risen] == [7, 6, 5, 4, 3]
    assert [m.change_minor for m in fallen] == [-7, -6, -5, -4, -3]


def test_movers_of_two_empty_periods() -> None:
    assert movers({}, {}, limit=5) == ([], [])


@pytest.mark.parametrize(("value", "expected"), [(5, 5), (0, 0), (-5, 0)])
def test_clamp_positive(value: int, expected: int) -> None:
    assert clamp_positive(value) == expected
