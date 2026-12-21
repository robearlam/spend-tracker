"""Budgets: how a month's spend stands against a monthly budget, and the suggested amounts.

Pure integer arithmetic on hundredths. Every currency is held in hundredths, so 1000 minor is $10
or 10 yen.
"""

from dataclasses import dataclass

from spend_tracker.domain.errors import BudgetAmountError
from spend_tracker.domain.money import parse_amount_minor
from spend_tracker.domain.reports import divide_rounded
from spend_tracker.domain.thresholds import (
    BUDGET_ROUND_MINOR,
    BUDGET_SUGGEST_AVERAGE_MONTHS,
    BUDGET_SUGGEST_PERCENT_BELOW,
    MAX_AMOUNT_MINOR,
)

# The widest an under-budget bar gets, so a full bar always means "at or over budget".
_UNDER_BAR_CAP = 99


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """A month's spend against one budget (both in hundredths)."""

    budget_minor: int
    spend_minor: int

    @property
    def is_over(self) -> bool:
        """Strictly more than the budget: spending exactly the budget is on track."""
        return self.spend_minor > self.budget_minor

    @property
    def over_minor(self) -> int:
        return max(self.spend_minor - self.budget_minor, 0)

    @property
    def left_minor(self) -> int:
        return max(self.budget_minor - self.spend_minor, 0)

    @property
    def percent(self) -> int:
        """How full the bar is, 0 to 100: empty for no (or negative) spend, full only at or over
        the budget, so a bar that is a few cents under never rounds up to full."""
        if self.spend_minor <= 0:
            return 0
        if self.spend_minor >= self.budget_minor:
            return 100
        return min(_UNDER_BAR_CAP, divide_rounded(self.spend_minor * 100, self.budget_minor))


def parse_budget_minor(text: str) -> int:
    """A typed budget as hundredths, with the same rules as an edited transaction's amount.

    Raises ``BudgetAmountError``: "Enter an amount greater than zero" for anything that is not a
    positive amount with at most two decimals, "Amount is too large" above ``MAX_AMOUNT_MINOR``.
    """
    amount = parse_amount_minor(text)
    if amount is None:
        raise BudgetAmountError("Enter an amount greater than zero")
    if amount > MAX_AMOUNT_MINOR:
        raise BudgetAmountError("Amount is too large")
    return amount


def suggest_budget_minor(three_month_total_minor: int) -> int | None:
    """A suggested monthly budget from the total spend of the last 3 months, or None.

    The average of those months, 10% below, rounded half up to a multiple of $10. A total that is
    zero or negative, or whose suggestion rounds to $0 (a 3-month total under $16.67), gets no
    suggestion: a budget of nothing is not a budget.
    """
    if three_month_total_minor <= 0:
        return None
    steps = divide_rounded(
        three_month_total_minor * (100 - BUDGET_SUGGEST_PERCENT_BELOW),
        BUDGET_SUGGEST_AVERAGE_MONTHS * 100 * BUDGET_ROUND_MINOR,
    )
    return min(steps * BUDGET_ROUND_MINOR, MAX_AMOUNT_MINOR) if steps > 0 else None


def amount_text(amount_minor: int) -> str:
    """An amount as it is typed into a field: ``600`` or ``600.50`` (no symbol, no commas)."""
    whole, fraction = divmod(amount_minor, 100)
    return f"{whole}.{fraction:02d}" if fraction else str(whole)
