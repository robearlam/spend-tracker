import datetime as dt

import pytest

from spend_tracker.domain.duplicates import (
    RowKey,
    duplicate_flags,
    normalise_description,
    row_key,
)

DAY = dt.date(2026, 11, 1)
CAFE = row_key(DAY, 550, "SQ *EXAMPLE CAFE")


@pytest.mark.parametrize(
    ("incoming", "stored", "expected"),
    [
        (2, 3, [True, True]),
        (2, 2, [True, True]),
        (3, 1, [True, False, False]),
        (2, 0, [False, False]),
        (0, 2, []),
    ],
)
def test_first_m_of_n_identical_rows_are_duplicates(
    incoming: int, stored: int, expected: list[bool]
) -> None:
    assert duplicate_flags([CAFE] * incoming, {CAFE: stored} if stored else {}) == expected


def test_different_amount_or_date_is_not_a_duplicate() -> None:
    other_amount = row_key(DAY, 551, "SQ *EXAMPLE CAFE")
    other_day = row_key(dt.date(2026, 11, 2), 550, "SQ *EXAMPLE CAFE")
    assert duplicate_flags([other_amount, other_day], {CAFE: 1}) == [False, False]


@pytest.mark.parametrize(
    ("text", "same"),
    [
        ("SQ  *EXAMPLE   CAFE", True),
        ("  SQ *EXAMPLE CAFE  ", True),
        ("SQ\t*EXAMPLE CAFE", True),
        ("sq *example cafe", False),
    ],
)
def test_whitespace_is_ignored_but_case_is_not(text: str, same: bool) -> None:
    assert (row_key(DAY, 550, text) == CAFE) is same


def test_normalise_description() -> None:
    assert normalise_description(" a \t b\n c ") == "a b c"


def test_existing_counts_are_not_changed() -> None:
    existing: dict[RowKey, int] = {CAFE: 1}
    duplicate_flags([CAFE, CAFE], existing)
    assert existing == {CAFE: 1}


def test_other_rows_between_do_not_disturb_the_count() -> None:
    other = row_key(DAY, 100, "OTHER")
    assert duplicate_flags([CAFE, other, CAFE], {CAFE: 1}) == [True, False, False]
