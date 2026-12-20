"""Calendar months as ``YYYY-MM`` strings, and grouping rows by day. Pure functions."""

import datetime as dt
from collections.abc import Callable, Iterable


def parse_month(text: str | None) -> str | None:
    """``text`` as a month if it is exactly ``YYYY-MM`` with month 1 to 12, else None."""
    if text is None or len(text) != 7 or text[4] != "-":
        return None
    year, month = text[:4], text[5:]
    if not (year.isascii() and year.isdigit() and month.isascii() and month.isdigit()):
        return None
    if int(year) < 1 or not 1 <= int(month) <= 12:
        return None
    return text


def month_of(day: dt.date) -> str:
    """The ``YYYY-MM`` of a date."""
    return f"{day.year:04d}-{day.month:02d}"


def _split(month: str) -> tuple[int, int]:
    return int(month[:4]), int(month[5:])


def month_bounds(month: str) -> tuple[dt.date, dt.date]:
    """The first day of ``month`` and the first day of the next month (end exclusive)."""
    year, number = _split(month)
    first = dt.date(year, number, 1)
    following = shift_month(month, 1)
    next_year, next_number = _split(following)
    return first, dt.date(next_year, next_number, 1)


def shift_month(month: str, delta: int) -> str:
    """``month`` moved forward (or back, when negative) by ``delta`` months."""
    year, number = _split(month)
    index = year * 12 + (number - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def day_groups[T](items: Iterable[T], key: Callable[[T], dt.date]) -> list[tuple[dt.date, list[T]]]:
    """Group consecutive ``items`` that share a date, keeping their order."""
    groups: list[tuple[dt.date, list[T]]] = []
    for item in items:
        day = key(item)
        if groups and groups[-1][0] == day:
            groups[-1][1].append(item)
        else:
            groups.append((day, [item]))
    return groups
