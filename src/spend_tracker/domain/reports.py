"""Pure arithmetic behind the dashboard: rounding, percentages, months and series to use."""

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


def top_series(totals_by_category: dict[int, int], limit: int = CHART_TOP_CATEGORIES) -> list[int]:
    """The ids of the ``limit`` categories with the largest positive totals, largest first
    (ties by id). Categories with nothing to show are never chosen."""
    positive = [(category, total) for category, total in totals_by_category.items() if total > 0]
    positive.sort(key=lambda pair: (-pair[1], pair[0]))
    return [category for category, _ in positive[:limit]]


def clamp_positive(value: int) -> int:
    """``value``, or 0 when it is negative (a month where refunds beat purchases)."""
    return max(value, 0)
