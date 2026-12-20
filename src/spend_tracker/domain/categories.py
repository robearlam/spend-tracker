"""The 13 default categories (ADR-004: defaults are code, referenced by stable keys)."""

from dataclasses import dataclass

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
