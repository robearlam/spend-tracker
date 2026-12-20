"""The default category list."""

from spend_tracker.domain.categories import DEFAULT_CATEGORIES, OTHER_KEY


def test_there_are_thirteen_in_the_prd_order() -> None:
    assert [category.name for category in DEFAULT_CATEGORIES] == [
        "Groceries",
        "Eating Out & Takeaway",
        "Bills & Utilities",
        "Subscriptions",
        "Transport & Fuel",
        "Home & Maintenance",
        "Shopping",
        "Fun & Entertainment",
        "Health & Personal Care",
        "Travel & Holidays",
        "Gifts & Charity",
        "Fees & Interest",
        "Other",
    ]


def test_keys_and_names_are_unique_and_other_is_last() -> None:
    keys = [category.key for category in DEFAULT_CATEGORIES]
    names = [category.name.lower() for category in DEFAULT_CATEGORIES]
    assert len(set(keys)) == 13
    assert len(set(names)) == 13
    assert keys[-1] == OTHER_KEY
