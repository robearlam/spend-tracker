# Build Record — T052: Break the report down by category or merchant

Task: T052
Run: RUN-2026-12-28-T052-BUILD
Date: 2026-12-28
Commit: 3ba618d

## Summary

The Reporting page now has a "Breakdown" card below "Spend over time", shown when the timeframe has
purchases or refunds: a doughnut and a table by category, or by merchant when a category is chosen,
with spend, share and change. A category's name is a link to the same timeframe with that category.

- `spend_and_count_by_key` reads spend and count by category or merchant.
- `spending_report` ranks the top series once and passes them to both the chart and the breakdown;
  `rank_keys` is removed. `SpendReport.breakdown` is new.
- `breakdown_data`, `Links.choose` and the partial `reporting/_breakdown.html` draw it. No
  JavaScript, migration, route or dependency change.
- The browser test's chart locator is now scoped to "Spend over time". README and CHANGELOG updated.

## Files Changed

- `src/spend_tracker/db/repositories/reports.py`
- `src/spend_tracker/services/reporting.py`
- `src/spend_tracker/web/charts.py`
- `src/spend_tracker/web/routes/reporting.py`
- `src/spend_tracker/web/templates/reporting/_breakdown.html` (new)
- `src/spend_tracker/web/templates/reporting/index.html`
- `tests/unit/test_reporting_service.py`, `tests/unit/test_charts_data.py`
- `tests/integration/test_reporting_routes.py`, `test_reporting_browser.py`,
  `test_hidden_equivalence.py`
- `tests/acceptance/test_f12_reporting_reports.py` (three skip decorators deleted)
- `factory/backlog/acceptance.toml`
- `README.md`, `CHANGELOG.md`

## Validation Evidence

Three runs of `factory/validate all` (two fix rounds).

| Run | lint | typecheck | build | test | screens |
|---|---|---|---|---|---|
| 1 | FAIL (PT018 in the new browser test) | FAIL (key types in `_breakdown`) | PASS | FAIL (3008 passed, 1 failed, 22 skipped) | PASS (21 passed) |
| 2 | FAIL (format, one line) | FAIL (key types) | PASS | PASS (3009 passed, 22 skipped) | PASS (21 passed) |
| 3 | PASS | PASS (291 source files) | PASS | PASS (3009 passed, 22 skipped) | PASS (21 passed) |

The run 1 test failure was in the new assertion in `test_hidden_equivalence.py`. It first sat inside
`_snapshot`, which also runs after the bulk step has moved every row to Shopping, so Groceries is
then empty. It now runs once, on the first snapshot after hiding.

The skipped tests include the Docker and installer tests, which were not run here, and the pending
T053 acceptance tests.

## Acceptance Tests Enabled

- AT-174 `test_f12_the_breakdown_lists_categories_with_share_and_change`
- AT-175 `test_f12_with_a_category_the_breakdown_lists_its_merchants`
- AT-176 `test_f12_pressing_a_category_in_the_breakdown_chooses_it`

All three pass.

## Assumptions and Follow-ups

- No screenshot of the breakdown was taken or looked at: there is no mockup, and the `reporting`
  screens belong to T053. The new browser test checks layout at 390 px and 1440 px, light and dark
  (stacked or beside, two-line rows on phones, no horizontal scroll, no console errors). It does not
  judge colours or spacing.

## Standards Additions

- None. The `breakdown-*` test ids are already in design standard section 8.
