# Task Plan — T056: Changes in regular spending

Task: T056
Run: RUN-2026-12-28-T056-PLAN
Date: 2026-12-28

## Goal

Reporting's "What changed" panel becomes "Changes in regular spending". It lists only merchants the user buys from again and again, so one-off purchases no longer fill it. "Biggest purchases" is where one-offs still show.

## Acceptance Criteria

1. A merchant is **regular** when it has a visible `purchase` in at least 3 different calendar months of the 12 whole months ending with the month of the chosen timeframe's last day (both ends included). Refunds, repayments and hidden rows do not count. All categories count, whatever category is chosen. Purchases later in the end month than a week or custom range count.
2. Only regular merchants are listed under `Spending up` and `Spending down`. The same set filters both periods. The filter applies before the five-per-side limit. Amounts, ordering and the category narrowing of amounts are as today.
3. A regular merchant with no spend in the chosen timeframe is listed as fallen. One with no spend in the previous timeframe is listed as risen.
4. "Nothing to compare" is judged on all merchants, before the filter: there is no comparison, or the chosen timeframe (and category) has no purchase or refund and no merchant has spend in the previous one. Then there is no panel.
5. Otherwise the panel has the heading `Changes in regular spending` followed by `from <previous timeframe>`. With both lists empty it shows `No changes in your regular spending` (`data-testid="mover-none"`) and neither column heading. With one list empty it shows both columns, with `Nothing rose` or `Nothing fell`.
6. No `New` marker, `mover-new` element or `Mover.is_new` field remains. The Insights `New` marker is untouched.
7. The window never goes before `date.min` or past `date.max`, and raises nothing at those edges.
8. `test_f12_what_changed_lists_the_merchants_that_rose` (AT-177) and `test_f12_what_changed_is_hidden_with_nothing_to_compare` (AT-178) are removed from `tests/acceptance/test_f12_reporting_reports.py`. Nothing else in that file changes. Its imports are all still used by other tests, so none is removed.
9. The All time performance test still passes (under 1 second).
10. The panel follows the design standard at desktop and 390 px, in light and dark (tokens only, no new colours).

Acceptance tests turned on (all in `tests/acceptance/test_f12_reporting_regular.py`; delete only the `skip` decorators):

- AT-192 `test_f12_only_regular_merchants_that_rose_are_listed`
- AT-193 `test_f12_regular_changes_are_hidden_with_nothing_to_compare`
- AT-194 `test_f12_a_one_off_in_the_previous_month_has_not_fallen`
- AT-195 `test_f12_a_regular_merchant_with_less_or_no_spend_has_fallen`
- AT-196 `test_f12_two_months_of_purchases_is_not_yet_regular`
- AT-197 `test_f12_regular_merchants_that_did_not_change_say_so`
- AT-198 `test_f12_a_week_compares_regular_spending_with_the_week_before`

The `pytest` import in that file becomes unused once all seven decorators are gone. Delete the `import pytest` line too, or `lint` fails. No other line changes.

## Design

No mockup. No migration, no new route, no new dependency, no CLI change.

### Constants (`domain/thresholds.py`)

```python
# PRD 007: a merchant is regular with a purchase in at least this many different calendar months ...
REGULAR_MERCHANT_MONTHS = 3
# ... of the whole months ending with the month the chosen timeframe ends in.
REGULAR_MERCHANT_WINDOW_MONTHS = 12
```

Change the `REPORT_MOVERS_SHOWN` comment from `"What changed"` to `"Changes in regular spending"`. Do not reuse `AVERAGE_MONTHS`.

### Domain (`domain/periods.py`)

```python
def regular_merchant_window(last_day: dt.date) -> tuple[dt.date, dt.date]:
    """The first and last day, both included, of the REGULAR_MERCHANT_WINDOW_MONTHS whole
    calendar months ending with the month of ``last_day``; never before ``date.min``."""
```

- Last day: `dt.date(year, month, calendar.monthrange(year, month)[1])`. Do not use `month_bounds`, which builds the first day of the next month and fails for December 9999.
- First day: `index = year * 12 + month - 1 - (REGULAR_MERCHANT_WINDOW_MONTHS - 1)`. If `index < 12` (before year 1) return `dt.date.min`, else `dt.date(index // 12, index % 12 + 1, 1)`.

### Query (`db/repositories/reports.py`)

```python
def regular_merchants(session: Session, first: dt.date, last: dt.date, min_months: int) -> set[str]:
```

`select(Transaction.merchant)` where `date >= first`, `date <= last`, `type == PURCHASE`, `VISIBLE`; `group_by(Transaction.merchant)`; `having(func.count(func.distinct(func.strftime("%Y-%m", Transaction.date))) >= min_months)`. No category condition. Update the module docstring: this query takes an inclusive last day and uses `strftime` in HAVING.

### Service (`services/reporting.py`, `_movers`; signature unchanged)

1. Read `now` and `earlier` with `spend_by_merchant`, as today (chosen category).
2. If `count == 0 and not any(earlier.values())`, return `None`.
3. `first, last = regular_merchant_window(scope.after - dt.timedelta(days=1))`; `regular = queries.regular_merchants(session, first, last, REGULAR_MERCHANT_MONTHS)`.
4. Keep only names in `regular` in both dicts, then call `movers(..., REPORT_MOVERS_SHOWN)`.
5. Return `Movers(risen, fallen)`, possibly with both lists empty.

`spending_report` already calls `_movers` only when there is a comparison. The comment on `SpendReport.movers` stays true. Delete `Mover.is_new` in `domain/reports.py` and its argument in `movers`.

### UI (`web/templates/reporting/_what_changed.html`)

- Heading text: `Changes in regular spending`. Keep the card, the `from ...` span, the file name and the element ids.
- When `report.movers.risen` and `report.movers.fallen` are both empty, render only `<p class="py-2 text-sm text-ui-muted" data-testid="mover-none">No changes in your regular spending</p>` below the head. Otherwise render the existing two-column grid.
- Delete the `mover.is_new` line.
- Update the comment at the top of the partial, and the "what changed" comment near line 118 of `reporting/index.html`. The `{% if report.movers %}` condition stays (a `Movers` with empty lists is truthy).

## Approach

This follows ADR-016: filter both periods' spend by a set of regular names from one grouped query, then rank with the existing `movers`. Nothing else in the report changes.

Files:

- `src/spend_tracker/domain/thresholds.py`, `domain/periods.py`, `domain/reports.py`
- `src/spend_tracker/db/repositories/reports.py`
- `src/spend_tracker/services/reporting.py` (import the window function and the constant)
- `src/spend_tracker/web/templates/reporting/_what_changed.html`, `reporting/index.html` (comment only)
- `tests/unit/test_reporting_service.py`, `test_reports_domain.py`, and the periods unit test module (the existing one for `domain/periods.py`)
- `tests/integration/test_hidden_equivalence.py`
- `tests/acceptance/test_f12_reporting_regular.py`, `test_f12_reporting_reports.py`
- `tests/support/site.py`, `tests/screens/test_screens.py`
- `README.md`, `CHANGELOG.md`

## Slices

1. **Window and constants.** Add the two constants and `regular_merchant_window`, with unit tests.
2. **Query.** Add `regular_merchants`. In the hidden equivalence test:
   - add `found["regular merchants"] = sorted(report_queries.regular_merchants(session, date(2025, 1, 1), date(2026, 12, 31), REGULAR_MERCHANT_MONTHS))` to `_snapshot`;
   - assert `snapshot["regular merchants"]` is non-empty before `_assert_same`;
   - in the second `SEEDS` list, before the `EXAMPLE BOOKSHOP` row (which must stay last), add `*_monthly(range(8, 10), 16, "EXAMPLE NEWSAGENT", "9.00")` and `(("2026-10-16", "EXAMPLE NEWSAGENT", "9.00"), True)`, with a comment: regular only if the hidden row counts.
3. **Filter and panel.** Change `_movers`, remove `is_new`, update the template. Update the unit tests of `movers` and the service (see Test Plan).
4. **Acceptance and support.** Remove AT-177 and AT-178. Delete the seven skip decorators and the unused `import pytest`. In `tests/support/site.py` remove `Mover.new` and its `new=row.child_text("mover-new")` line, and change the `Mover` docstring to name the new heading. Keep `no_regular_changes` and `text`.
5. **Screens and docs.**
   - In `test_screen`, for `reporting` and `reporting-phone`, expect `mover-up-row` and `mover-down-row` (first of each) to be visible. The design dataset with the busy November gives both (FRESHWAY fell, METRO FUEL rose).
   - README, Reporting section: replace the "What changed" sentence. Say that **Changes in regular spending** shows which regular merchants' spend rose or fell since the timeframe before, a regular merchant being one with purchases in at least three of the twelve months ending with the timeframe's last month.
   - CHANGELOG line "Top merchants, what changed and biggest purchases on Reporting": replace "what changed" with "changes in regular spending (merchants bought from in at least three months of the last twelve)".
6. Run `factory/validate all` and look at the reporting screenshots.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 (regular rule) | New service unit tests: two months is not regular and three is; two purchases in one month count once; a refund-only month and a repayment-only month do not count; a hidden purchase does not count (`services.hidden.hide`); a purchase in the 12th month back counts and one in the 13th does not; a purchase later in the end month than a week or custom range counts. AT-196, AT-198. Hidden equivalence test |
| 2 (filter, limit, category) | Service unit tests: six regular risers give five, and larger one-off changes do not take a place; with a category chosen, a merchant whose three months span other categories is listed with that category's amounts only. AT-192, AT-194 |
| 3 (no spend on one side) | AT-193, AT-195, AT-198 |
| 4 (hidden) | Service unit tests: nothing in either timeframe gives `movers is None`; All time gives None; an empty timeframe after one-off spending only gives `Movers([], [])`, not None. AT-193 |
| 5 (heading and empty state) | AT-192, AT-193, AT-196, AT-197. One side empty: AT-192 (`Nothing fell`) |
| 6 (no New) | `movers` unit tests without `is_new`; AT-192, AT-198 |
| 7 (window edges) | Parametrised unit test of `regular_merchant_window`: 2026-11-30 and 2026-11-15 give (2025-12-01, 2026-11-30); 2024-02-15 gives (2023-03-01, 2024-02-29); 2025-02-01 gives (2024-03-01, 2025-02-28); `date.min` gives (`date.min`, 0001-01-31); 0001-12-05 gives (`date.min`, 0001-12-31); 0002-01-05 gives (0001-02-01, 0002-01-31); `date.max` gives (9999-01-01, `date.max`) |
| 8 | Review of the diff |
| 9 | `tests/integration/test_reporting_performance.py`, unchanged |
| 10 | `factory/validate screens` (`reporting`, `reporting-phone`, light); dark relies on the existing token classes |

Existing tests that must change:

- `test_what_changed_compares_the_merchants_of_both_timeframes`: give `GONE` and `ARRIVED` purchases in three months each inside December 2025 to November 2026, keeping their October and November amounts as they are now (`ARRIVED` gets no October row). Drop `is_new` from the assertions.
- `test_an_empty_timeframe_after_a_spending_one_lists_what_fell`: all seeded rows are one merchant, `Example Shop`, with purchases in only September and November. Add `(date(2026, 10, 5), 100, "purchase", "Groceries")` to this test's rows so it is regular. The expected December fall stays `-22000`.
- `test_movers_split_rises_from_falls_over_both_periods`: drop the `is_new` element and the "is new too" comment.

## Risks

- A merchant stored under two names is judged separately (accepted in ADR-016).
- The equivalence test's new seed rows change that test's data. If another assertion there moves, adjust the new rows (dates or amount), not the assertion.
- Other unit or integration tests that expect a row in this panel from a single month of data would now see the empty message. None was found beyond those listed.

## Decisions

Each is in the decision log.

- The empty state is one muted paragraph with test id `mover-none`, not the icon `empty_state` macro: it matches the `Nothing rose` and `Nothing fell` lines in the same card.
- "Has spend in the previous timeframe" means a non-zero net spend, as today: the current hide rule is unchanged.
- The window function returns an inclusive first and last day and the query uses `date <= last`: the day after 31 December 9999 does not exist.
- The existing Unreleased CHANGELOG line is reworded and no Changed entry is added: the task asks for edits where the panel is described.
- The screen test asserts a risen and a fallen row, and the equivalence seed gains a merchant with two visible months and one hidden: the screenshot then shows the lists, and the new query is tested against hidden rows.
