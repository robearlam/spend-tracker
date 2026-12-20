"""The statement period: two dated ends on a line that is not a transaction."""

from collections.abc import Iterable
from itertools import pairwise

from spend_tracker.domain.statement_reader.dates import find_dates, resolve, scan_leading_dates
from spend_tracker.domain.statement_reader.models import StatementPeriod

_JOINERS = frozenset({"to", "until", "through", "-", "\u2013", "\u2014"})


def starts_with_date(line: str, date_format: str) -> bool:
    dates, _ = scan_leading_dates(line, date_format)
    return bool(dates)


def find_period(lines: Iterable[str], date_format: str) -> StatementPeriod | None:
    """The first ``<date> to <date>`` in the lines, both with years; the earlier is the start."""
    for line in lines:
        if starts_with_date(line, date_format):
            continue
        found = find_dates(line, date_format)
        for (_, first_end, first), (second_start, _, second) in pairwise(found):
            if not (first.has_year and second.has_year):
                continue
            if line[first_end:second_start].strip().lower() not in _JOINERS:
                continue
            start, end = resolve(first, None), resolve(second, None)
            if start is None or end is None:
                continue
            return StatementPeriod(min(start, end), max(start, end))
    return None
