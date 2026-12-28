# Build Record — T054: Show the merchants behind a category increase

Task: T054
Run: RUN-2026-12-28-T054-BUILD
Commit: 0dc6372

## Summary

A category increase on Insights now shows up to three previous months beside the selected one, up to
five merchants behind the increase (with `New` where there was no earlier spend in the category) and
a `See in Reporting` link. All four plan slices are done. The recommendation rule, title, detail,
saving, ranking and transaction list are unchanged. There is no schema change or new dependency.

## Files Changed

- `src/spend_tracker/domain/thresholds.py`: `CREEP_PREVIOUS_MONTHS`, `CREEP_MERCHANTS_SHOWN`.
- `src/spend_tracker/domain/insights.py`: `MerchantIncrease`, `merchant_increases`.
- `src/spend_tracker/db/repositories/insights.py`: `category_merchant_spend_by_month`.
- `src/spend_tracker/services/insights.py`: `MonthSpend`, `CategoryIncrease`, `InsightItem.increase`.
- `src/spend_tracker/web/routes/insights.py`: `Links.reporting`.
- `src/spend_tracker/web/templates/insights/_recommendation.html`: the increase block.
- `CHANGELOG.md`: one line under Unreleased / Added.
- `tests/unit/test_insights_domain.py`, `tests/unit/test_insights_service.py`,
  `tests/integration/test_insights_routes.py`, `tests/integration/test_hidden_equivalence.py`:
  tests from the Test Plan.
- `tests/acceptance/test_f07_insights_increase.py`: removed the four `skip` decorators and the then
  unused `import pytest`. No assertion or input changed.
- `factory/backlog/acceptance.toml`: AT-183 to AT-186 enabled.
- `factory/work/T054/plan.md`: one blank line added in a code block (see Assumptions and Follow-ups).

## Validation Evidence

- `factory/validate all` (first run): FAIL, 4/5. Lint failed on `ruff format --check` for
  `services/insights.py` and `factory/work/T054/plan.md`. typecheck, build, test (2941 passed,
  33 skipped) and screens (21 passed) passed.
- `uv run ruff format src/spend_tracker/services/insights.py`, then the blank line in the plan.
- `factory/validate all` (second run): PASS, 5/5.
  - lint: passed; 4 import contracts kept; repository hygiene clean.
  - typecheck: no issues in 288 source files.
  - build: passed.
  - test: 2941 passed, 33 skipped, 1 warning.
  - screens: 21 passed, 1 warning.

Screens: `factory/screens/insights.png` and `insights-phone.png` were read. The design seed produces
three category increases, so both show the new block. `insights.png` was compared with its mockup;
the mockup has no Recommendations card, so it gives no target for the block. `insights-phone.png`
was not compared with its mockup. Dark mode was not checked visually; the block uses tokens only.

## Acceptance Tests Enabled

- AT-183 `test_f07_a_category_increase_shows_the_previous_months`
- AT-184 `test_f07_a_category_increase_lists_the_merchants_behind_it`
- AT-185 `test_f07_see_in_reporting_opens_the_month_and_category`
- AT-186 `test_f07_a_category_increase_shows_fewer_months_with_less_data`

All four ran and passed. `tests/acceptance/test_f07_insights.py` passed unedited.

## Standards Additions

- `data-testid` values: `insight-month`, `insight-merchant-row`, `insight-merchant-name`,
  `insight-merchant-spend`, `insight-merchant-increase`, `insight-merchant-new`, `see-in-reporting`.

## Assumptions and Follow-ups

- Phone layout fault, not fixed: at 390 px the recommendation titles and details wrap to about one
  character per line. The saving column in the header row of `_recommendation.html` does not shrink,
  and its "estimated saving, 12 months to ..." caption takes nearly all the width. It shows on cards
  without the new block too, and this task did not change that row. It is outside the plan and needs
  its own task or a QA decision.
- The plan's code block lacked one blank line and `ruff format --check` covers Markdown code blocks,
  so lint failed on it. The edit is whitespace only and is recorded in `factory/decisions.md`.
