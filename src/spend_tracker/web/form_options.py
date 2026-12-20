"""Option lists for the currency and date format selects (create account and Settings)."""

from spend_tracker.domain.currencies import (
    CURRENCIES,
    DATE_FORMATS,
    currency_label,
    default_date_format,
)

# (value, label, attributes) for the two selects; each currency carries the date format it suggests.
CURRENCY_OPTIONS = [
    (
        currency.code,
        currency_label(currency),
        {"data-date-format": default_date_format(currency.code)},
    )
    for currency in CURRENCIES
]
DATE_FORMAT_OPTIONS: list[tuple[str, str, dict[str, str]]] = [
    (date_format, date_format, {}) for date_format in DATE_FORMATS
]
