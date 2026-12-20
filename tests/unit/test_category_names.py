"""Category name rules and the pre-chosen colour (PRD F4)."""

import pytest

from spend_tracker.domain.categories import choose_colour_index, clean_category_name
from spend_tracker.domain.errors import CategoryNameError, DuplicateCategoryError

MESSAGE = "Category name must be 1 to 40 characters"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Pets", "Pets"),
        ("  Pets  ", "Pets"),
        ("\tDining Out\n", "Dining Out"),
        ("x", "x"),
        ("a" * 40, "a" * 40),
        ("  " + "b" * 40 + "  ", "b" * 40),
        ("Café & Thé", "Café & Thé"),
        ("日本語", "日本語"),
    ],
)
def test_a_good_name_is_trimmed(text: str, expected: str) -> None:
    assert clean_category_name(text) == expected


@pytest.mark.parametrize("text", ["", " ", "   \t\n", "a" * 41, "  " + "c" * 41])
def test_a_name_outside_one_to_forty_characters_is_refused(text: str) -> None:
    with pytest.raises(CategoryNameError) as error:
        clean_category_name(text)
    assert error.value.message == MESSAGE


def test_the_duplicate_message_quotes_the_stored_name() -> None:
    assert (
        DuplicateCategoryError("Groceries").message
        == 'A category called "Groceries" already exists'
    )


@pytest.mark.parametrize(
    ("used", "expected"),
    [
        ([], 1),
        ([1, 2, 3], 4),
        ([1, 3], 2),  # the first gap
        ([2, 3, 4], 1),
        (list(range(1, 13)), 13),
        (list(range(1, 14)), 1),  # all used once: the lowest index wins the tie
        ([*range(1, 14), 1], 2),  # 1 is used twice, so 2 is now the lowest least-used
        ([*range(1, 14), *range(1, 14), 5], 1),
        ([*range(1, 14), 1, 2, 4], 3),
        ([13, 13, 13, *range(1, 13)], 1),
    ],
)
def test_the_pre_chosen_colour(used: list[int], expected: int) -> None:
    assert choose_colour_index(used) == expected
