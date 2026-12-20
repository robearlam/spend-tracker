"""The totals check: extracted sums against the totals a statement prints about itself."""

import pytest

from spend_tracker.domain.statement_reader import (
    StatementTotals,
    TotalsMismatch,
    check_totals,
)


@pytest.mark.parametrize(
    ("totals", "purchases", "credits", "expected"),
    [
        (StatementTotals(119520, 50000), 119520, 50000, []),
        (
            StatementTotals(119520, None),
            118020,
            0,
            [TotalsMismatch("purchases", 118020, 119520)],
        ),
        (
            StatementTotals(None, 60000),
            0,
            51500,
            [TotalsMismatch("credits", 51500, 60000)],
        ),
        (
            StatementTotals(100, 200),
            101,
            199,
            [TotalsMismatch("purchases", 101, 100), TotalsMismatch("credits", 199, 200)],
        ),
        (StatementTotals(None, None), 5, 5, []),
    ],
)
def test_check_totals_reports_only_printed_totals_that_differ(
    totals: StatementTotals, purchases: int, credits: int, expected: list[TotalsMismatch]
) -> None:
    assert check_totals(totals, purchases, credits) == expected
