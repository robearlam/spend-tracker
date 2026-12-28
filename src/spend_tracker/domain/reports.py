"""Pure arithmetic behind the dashboard and Reporting: rounding, percentages, months, series to use
and the merchants whose spend changed."""

from dataclasses import dataclass

from spend_tracker.domain.months import months_between, shift_month
from spend_tracker.domain.thresholds import AVERAGE_MONTHS, CHART_TOP_CATEGORIES


def divide_rounded(total: int, count: int) -> int:
    """``total / count`` as an integer, halves rounded away from zero (``count`` is positive)."""
    if count <= 0:
        raise ValueError("count must be positive")
    quotient, remainder = divmod(abs(total), count)
    if remainder * 2 >= count:
        quotient += 1
    return quotient if total >= 0 else -quotient


def percent_tenths(part: int, whole: int) -> int | None:
    """``part`` as a share of ``whole`` in tenths of a percent (``247`` is 24.7%), halves rounded
    away from zero. None when ``whole`` is zero or negative: there is nothing to compare with."""
    if whole <= 0:
        return None
    return divide_rounded(part * 1000, whole)


def whole_percent(part: int, whole: int) -> int | None:
    """``part`` as a whole percentage of ``whole``, halves rounded away from zero. None when
    ``whole`` is zero or negative."""
    if whole <= 0:
        return None
    return divide_rounded(part * 100, whole)


def average_window(selected: str, first_month: str) -> list[str]:
    """The months the 12-month average covers: up to 12 before ``selected``, none before the data
    starts at ``first_month``. Empty when ``selected`` is the first month."""
    start = max(first_month, shift_month(selected, -AVERAGE_MONTHS))
    return months_between(start, shift_month(selected, -1))


def top_series[K: (int, str)](totals: dict[K, int], limit: int = CHART_TOP_CATEGORIES) -> list[K]:
    """The ``limit`` keys (category ids or merchant names) with the largest positive totals,
    largest first (ties by key). Keys with nothing to show are never chosen."""
    positive = [(key, total) for key, total in totals.items() if total > 0]
    positive.sort(key=lambda pair: (-pair[1], pair[0]))
    return [key for key, _ in positive[:limit]]


@dataclass(frozen=True, slots=True)
class Mover:
    """A merchant whose spend differs between two periods."""

    name: str
    before_minor: int
    now_minor: int
    change_minor: int  # now minus before, never 0
    is_new: bool  # nothing was spent there before


def movers(
    now: dict[str, int], before: dict[str, int], limit: int
) -> tuple[list[Mover], list[Mover]]:
    """The ``limit`` merchants whose spend rose most and the ``limit`` whose spend fell most, over
    the merchants of either period (equal changes by name)."""
    changed = [
        Mover(
            name=name,
            before_minor=before.get(name, 0),
            now_minor=now.get(name, 0),
            change_minor=now.get(name, 0) - before.get(name, 0),
            is_new=before.get(name, 0) <= 0,
        )
        for name in now.keys() | before.keys()
        if now.get(name, 0) != before.get(name, 0)
    ]
    risen = sorted(
        (each for each in changed if each.change_minor > 0),
        key=lambda each: (-each.change_minor, each.name),
    )
    fallen = sorted(
        (each for each in changed if each.change_minor < 0),
        key=lambda each: (each.change_minor, each.name),
    )
    return risen[:limit], fallen[:limit]


def clamp_positive(value: int) -> int:
    """``value``, or 0 when it is negative (a month where refunds beat purchases)."""
    return max(value, 0)
