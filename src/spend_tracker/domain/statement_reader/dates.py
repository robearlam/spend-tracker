"""Dates printed on statement lines: finding them, ordering day and month, filling in years."""

import re
from dataclasses import dataclass
from datetime import date

from spend_tracker.domain.statement_reader.models import StatementPeriod
from spend_tracker.domain.statement_reader.tokens import DATE_REGEX, MONTHS


@dataclass(frozen=True, slots=True)
class RawDate:
    """A date as printed: candidate (year, month, day) readings in order of preference.

    The year is ``None`` when the text month was printed without one.
    """

    candidates: tuple[tuple[int | None, int, int], ...]
    has_year: bool


def _raw_from_match(match: re.Match[str], date_format: str) -> RawDate:
    year: int | None
    if match.group("iy"):
        year, first, second = int(match.group("iy")), int(match.group("im")), int(match.group("id"))
        return RawDate(((year, first, second), (year, second, first)), True)
    if match.group("na"):
        first, second = int(match.group("na")), int(match.group("nb"))
        year_text = match.group("ny")
        year = int(year_text) + (2000 if len(year_text) == 2 else 0)
        day_first = ((year, second, first), (year, first, second))
        month_first = ((year, first, second), (year, second, first))
        return RawDate(month_first if date_format == "MM/DD/YYYY" else day_first, True)
    if match.group("dd"):
        year_text = match.group("dy")
        year = int(year_text) if year_text else None
        return RawDate(
            ((year, MONTHS[match.group("dm").lower()], int(match.group("dd"))),), bool(year)
        )
    year_text = match.group("my")
    year = int(year_text) if year_text else None
    return RawDate(((year, MONTHS[match.group("mm").lower()], int(match.group("md"))),), bool(year))


def resolve_missing_year(month: int, day: int, period: StatementPeriod | None) -> date | None:
    """The date a year-less day and month falls on: inside the period, else nearest to it."""
    if period is None:
        return None
    best: date | None = None
    best_distance: int | None = None
    for year in range(period.start.year - 1, period.end.year + 2):
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if period.start <= candidate <= period.end:
            return candidate
        distance = min(abs((candidate - period.start).days), abs((candidate - period.end).days))
        if best_distance is None or distance < best_distance:
            best, best_distance = candidate, distance
    return best


def resolve(raw: RawDate, period: StatementPeriod | None) -> date | None:
    """The first reading that is a real date, or ``None`` when none is."""
    for year, month, day in raw.candidates:
        if year is None:
            resolved = resolve_missing_year(month, day, period)
            if resolved is not None:
                return resolved
            continue
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return None


def scan_leading_dates(text: str, date_format: str) -> tuple[list[RawDate], str]:
    """Up to two dates at the start of ``text`` and the text after them (stripped)."""
    dates: list[RawDate] = []
    position = 0
    while len(dates) < 2:
        match = DATE_REGEX.match(text, position)
        if match is None:
            break
        dates.append(_raw_from_match(match, date_format))
        position = match.end()
        while position < len(text) and text[position].isspace():
            position += 1
    return dates, text[position:].strip()


def find_dates(text: str, date_format: str) -> list[tuple[int, int, RawDate]]:
    """Every date anywhere in ``text`` with its start and end positions."""
    return [
        (m.start(), m.end(), _raw_from_match(m, date_format)) for m in DATE_REGEX.finditer(text)
    ]
