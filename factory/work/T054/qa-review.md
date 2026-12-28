# QA Review — T054: Show the merchants behind a category increase

Task: T054
Run: RUN-2026-12-28-T054-QA
Base: 798992821e415460d06eac540f593c0d45c93369
Build commit: 0dc6372

## Verdict

Pass With Minor Issues

The task meets its acceptance criteria and has no blocking issue. One serious fault on the same screen
predates this task: at 390 px the recommendation titles and details are unreadable (Issue 1). It should
be fixed soon.

`factory/validate all`, run in this review: PASS 5/5 (lint, typecheck, build, test with 2941 passed and
33 skipped, screens with 21 passed). Dark mode was not checked visually (see criterion 7).

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Up to three previous months inside the data, then the selected one, zero for no spend | Met | `_category_increase` uses `window[-CREEP_PREVIOUS_MONTHS:]` plus the selected month; `average_window` starts no earlier than the data. AT-183, AT-186 and two service tests (three-month cap, zero and negative months) pass. |
| 2 | Up to five merchants above their own average, largest first, ties by name, `New` | Met (see Issue 2 for case-only spellings) | `merchant_increases` reuses `monthly_average` over the category's window. AT-184, domain tests (order, tie, cap, at or below average, negative and zero months, `New`) and the other-category service test pass. |
| 3 | Page contract inside `recommendation`, after its detail | Met | `_recommendation.html` holds all seven test ids in the article, after the header row. `Links.reporting` builds `/reporting?month=&category=`. AT-185 and the route tests pass, including the HTMX dismiss fragment. |
| 4 | No other kind has the elements; Dashboard and "Above your usual" unchanged | Met | `increase` is set only in the creep loop. `_above_usual.html` and `dashboard/` are not in the diff. Service and route tests pass. |
| 5 | No "recurring", "went up" or other title text in the added wording | Met | Added wording is `Month by month`, `Behind the increase`, `up`, `New`, `See in Reporting`. Route test passes. |
| 6 | Hidden transactions not counted | Met | The new query filters on `VISIBLE`; it is called directly in `test_hidden_equivalence.py`, which passes. |
| 7 | Design standard section 8, fits 390 px and 1440 px, light and dark, rest of screen matches mockups | Met, with dark mode checked by code only | See below. |

Criterion 7, from the screens built in this run:

- 1440 px: the block shows four month tiles in a row, the merchant row and the link. The mockup has no
  Recommendations card, so it gives no target for the block. "Above your usual", Budgets, Recurring
  payments and Price rises keep the mockup's layout.
- 390 px: the block shows the tiles two by two, then the merchant row and the link, with no sideways
  scrolling. The lower sections keep the layout of `insights-phone.png`. The full-page image is very
  tall and was viewed scaled down, so only layout was compared at this width, not fine spacing.
- The header row of each recommendation is broken at 390 px. That is Issue 1, not the new block.
- Dark mode: not run, as the screens are light only. The added classes are all token utilities
  (`ui-surface`, `ui-muted`, `ui-border`, `ui-warning`, `ui-accent-text`), with no literal colours.

Other checks:

- `tests/acceptance/test_f07_insights_increase.py`: only the four `skip` decorators and the then unused
  `import pytest` were removed. No assertion or input changed. `test_f07_insights.py` is untouched.
- No new or changed test defines a stand-in of an internal interface.
- No change under `.github/`, no schema change and no new dependency.
- Build's edit to `plan.md` is one blank line and is recorded in the decision log.

## Correctness Pass Findings

1. `_recommendation.html:15`, titles wrap one character per line at 390 px: **confirmed, pre-existing,
   not worsened**. The header row is identical at the base commit. Cards without the new block show
   the same fault in `insights-phone.png`. The new block is a separate full-width sibling below that
   row, so it does not change the row's widths. Non-blocking (Issue 1).
2. `services/insights.py:252`, one merchant listed twice under case-only spellings: **confirmed by
   reading the code**, not run. `validate_edit` keeps the typed case, and both the new query and the
   series group on the exact `Transaction.merchant`, so a one-off rename to `Example Diner` would
   appear as a second merchant tagged `New`. Non-blocking (Issue 2).

## Issues

### 1. Recommendation titles and details are unreadable at 390 px — Medium, non-blocking

`src/spend_tracker/web/templates/insights/_recommendation.html:14-19`. The saving column is `shrink-0`
and its caption `estimated saving, 12 months to <month>` does not wrap, so the title column shrinks to
about one character. Every entry with a saving is affected, and the phone page becomes many times
longer than it should be.

It does not block because it predates this task, the header row is outside the plan and unchanged, and
it breaks none of this task's criteria: the added block fits and the page does not scroll sideways. It
is nevertheless a real fault in normal phone use.

### 2. Case-only spellings count as different merchants — Low, non-blocking

`src/spend_tracker/db/repositories/insights.py:79` and `services/insights.py:252`. After a "Just this
transaction" rename that changes only the case, "Behind the increase" lists the merchant twice, one
row wrongly tagged `New`.

It does not block because it needs an unusual manual edit, and the other merchant totals (risers,
Reporting's top merchants) group the same way.

## Test Coverage Review

- Criteria 1 to 6 each have tests that would fail without the change, at domain, service, route and
  acceptance level. The hidden equivalence line covers the new query even when the seed gives no
  category increase.
- Criterion 7 has no automated check beyond the screenshots. No screen is rendered in dark mode.
- No test covers two spellings of one merchant (Issue 2).

## Follow-ups

One candidate follow-up task, "Insights tidy-up", in this order:

1. Make the recommendation header wrap on phones, with the saving below the title, and check
   `insights-phone.png` again.
2. Group merchants by `merchant_key` in the increase breakdown, with a test. Decide at the same time
   whether risers and Reporting should do the same.
