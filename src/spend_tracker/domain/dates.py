"""Formatting and parsing of the three date formats a person can choose."""

from datetime import date

from spend_tracker.domain.currencies import DATE_FORMATS

_SEPARATORS = {"DD/MM/YYYY": "/", "MM/DD/YYYY": "/", "YYYY-MM-DD": "-"}


def _check_format(fmt: str) -> None:
    if fmt not in DATE_FORMATS:
        raise ValueError(f"Unknown date format: {fmt}")


def format_date(d: date, fmt: str) -> str:
    _check_format(fmt)
    if fmt == "DD/MM/YYYY":
        return f"{d.day:02d}/{d.month:02d}/{d.year:04d}"
    if fmt == "MM/DD/YYYY":
        return f"{d.month:02d}/{d.day:02d}/{d.year:04d}"
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"


def parse_date(text: str, fmt: str) -> date:
    """Read a date written in ``fmt``; ``ValueError`` when it does not match.

    Only zero-padded, four-digit-year dates are accepted.
    """
    _check_format(fmt)
    parts = text.strip().split(_SEPARATORS[fmt])
    if len(parts) != 3 or not all(part.isascii() and part.isdigit() for part in parts):
        raise ValueError(f"{text!r} is not a {fmt} date")
    first, second, third = parts
    if fmt == "YYYY-MM-DD":
        year_text, month_text, day_text = first, second, third
    elif fmt == "MM/DD/YYYY":
        month_text, day_text, year_text = first, second, third
    else:
        day_text, month_text, year_text = first, second, third
    if len(year_text) != 4 or len(month_text) != 2 or len(day_text) != 2:
        raise ValueError(f"{text!r} is not a {fmt} date")
    return date(int(year_text), int(month_text), int(day_text))
