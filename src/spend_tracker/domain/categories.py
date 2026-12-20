"""The 13 default categories (ADR-004: defaults are code, referenced by stable keys)."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from spend_tracker.domain.errors import CategoryNameError
from spend_tracker.domain.thresholds import CATEGORY_COLOUR_COUNT, CATEGORY_NAME_MAX_LENGTH

OTHER_KEY = "other"


@dataclass(frozen=True, slots=True)
class DefaultCategory:
    key: str
    name: str


# In the PRD's order; the position is the category's colour index and sort order (1 to 13).
DEFAULT_CATEGORIES: tuple[DefaultCategory, ...] = (
    DefaultCategory("groceries", "Groceries"),
    DefaultCategory("eating_out", "Eating Out & Takeaway"),
    DefaultCategory("bills_utilities", "Bills & Utilities"),
    DefaultCategory("subscriptions", "Subscriptions"),
    DefaultCategory("transport_fuel", "Transport & Fuel"),
    DefaultCategory("home_maintenance", "Home & Maintenance"),
    DefaultCategory("shopping", "Shopping"),
    DefaultCategory("fun_entertainment", "Fun & Entertainment"),
    DefaultCategory("health_personal_care", "Health & Personal Care"),
    DefaultCategory("travel_holidays", "Travel & Holidays"),
    DefaultCategory("gifts_charity", "Gifts & Charity"),
    DefaultCategory("fees_interest", "Fees & Interest"),
    DefaultCategory(OTHER_KEY, "Other"),
)


def clean_category_name(text: str) -> str:
    """The name trimmed; ``CategoryNameError`` unless it is 1 to 40 characters."""
    name = text.strip()
    if not name or len(name) > CATEGORY_NAME_MAX_LENGTH:
        raise CategoryNameError
    return name


def choose_colour_index(used: Sequence[int]) -> int:
    """The palette index (1 to 13) for a new category: the first one nobody uses, else the least
    used one (the lowest index on a tie)."""
    counts = Counter(used)
    palette = range(1, CATEGORY_COLOUR_COUNT + 1)
    return min(palette, key=lambda index: (counts[index], index))
