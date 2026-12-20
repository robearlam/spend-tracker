"""Duplicate detection: which uploaded rows are already in the database.

Rows match on original date, original amount and original description (whitespace-normalised,
otherwise exact). With N identical rows uploaded and M already stored, the first M uploaded rows
are the duplicates and the other ``max(N - M, 0)`` are new.
"""

import datetime as dt
from collections.abc import Mapping, Sequence

RowKey = tuple[dt.date, int, str]  # date, amount_minor, normalised description


def normalise_description(text: str) -> str:
    """Collapse runs of whitespace and trim the ends; case is kept."""
    return " ".join(text.split())


def row_key(date: dt.date, amount_minor: int, description: str) -> RowKey:
    return (date, amount_minor, normalise_description(description))


def duplicate_flags(incoming: Sequence[RowKey], existing: Mapping[RowKey, int]) -> list[bool]:
    """One flag per incoming row, in order: True when it matches a stored row.

    For each key the first ``existing[key]`` occurrences are duplicates.
    ``existing`` is not changed.
    """
    used: dict[RowKey, int] = {}
    flags: list[bool] = []
    for key in incoming:
        seen = used.get(key, 0)
        flags.append(seen < existing.get(key, 0))
        used[key] = seen + 1
    return flags
