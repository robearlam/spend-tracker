# QA Review — T023: Budgets and suggested budgets

Run: RUN-2026-12-21-T023-QA
Base commit: ffe54c04e54b18036ad8a99108bc53c98434d6b8

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test with 1945 passed and 13 skipped for unrelated F10/Docker, screens 19 passed). No blocking issues.

## Acceptance Criteria Review

AT-068 and AT-069: the diff of `tests/acceptance/test_f07_insights.py` removes only the two skip decorators and the unused `PENDING_BUDGETS` constant. No assertion changed. `acceptance.toml` is flipped to enabled. Both tests pass in the full run.

1. Storage: `0009_create_budget.py`, the `Budget` model and the migration comparison test are green, and a cascade test was added.
2. Set, change, clear: `POST /budgets/{id}` has an HTMX fragment path and a 303 plain path. `set_budget` handles blank as clear. Covered in `test_budgets_routes.py` and the browser test.
3. Validation: `parse_budget_minor` uses the shared parser and gives the two PRD messages. The route returns 400 and the cell keeps the typed value. `app.js` `htmx:beforeSwap` is scoped to `[data-swap-errors]`.
4. Over budget is `spend > budget`, with `BudgetStatus` unit tests for equal, one unit over and negative spend.
5. Insights Budgets card: dot, name, bar from `data-percent` and left/over text. `_budgets.html` has no `style=`. Checked against the rendered screen.
6. Dashboard: the Budget column, the Budgets stat card and the transaction count moved to the card head, with tests.
7. Both pages read `services.budgets.budget_lines`, so the over-budget set is shared. An integration equality test exists.
8. Suggest mode is `?suggest=1` plus the bulk POST, with a 3-month window and half-up rounding. Domain and service tests cover it, and AT-069 passes.
9. Bulk save skips blanks, is all-or-nothing, and returns 400 with the typed values.
10. Category delete removes the budget and rename keeps it (unit tests).
11. Login and CSRF are covered by the existing gate, with route tests for 303 and 403.
12. Layout: I compared `factory/screens/insights.png` and `categories.png` with the mockups. The Budgets card (dot, bar, "$86.75 over budget", Edit budgets and Suggest budgets) and the Categories budget column (`$` prefix, right-aligned input, "Monthly budget is optional") match. The larger Insights page shows more recommendations than the mockup because the seeded data differs, which is not a deviation in the budget UI. The grid-ratio change is disclosed in the build notes.
13. Validate all passes.

The build-record deviations are acceptable: Categories grid 11fr/12fr, `hx-trigger="change, submit"`, and edits to existing tests limited to location or wording (checked in the diff).

## Correctness Pass Findings

1. `_budget_cell.html:10` (reported as :24; the `hx-trigger` is on line 10), double POST on Enter. Confirmed in principle, but harmless. Both requests carry the same value and the save is an idempotent upsert, so the outcome is identical. The invalid case returns the same 400 twice. Non-blocking, Low. Dropping `submit` from the trigger would break the no-JS-equivalent Enter path under HTMX, so leave it or add `hx-sync="this:replace"`.
2. Focus after an outerHTML swap. After Tab the focus has already left the field, so nothing is lost. After Enter the input is replaced and has no id for HTMX to restore focus. Confirmed, minor. Non-blocking, Low.
3. `current_url` is not passed by the HTMX cell responses, so the hidden `next` falls back to `/categories`. Confirmed. It only matters if a later submit goes through the plain (no-JS) path, which HTMX handles anyway, so search and page are lost only without JS. Non-blocking, Low.
4. `routes/budgets.py:105-114`, bulk save: an unknown or stale id produces a 400 whose error has no displayed row. Non-decimal ids and length mismatches are silently dropped by `isdecimal` and `strict=False`. Reproducible only with a stale form (category deleted in another tab) or a forged post. Non-blocking, Low.
5. `suggest_budget_minor` has no upper bound. `MAX_AMOUNT_MINOR` is 999,999,999 (9,999,999.99), so the suggestion would exceed it only above about $11M of 3-month spend in one category. Not realistic for a personal card. Non-blocking, Low.

No finding contradicts an acceptance criterion or a recorded decision, so none go to the decision log.

## Issues

All non-blocking:

- Low: Enter fires two identical POSTs (finding 1). Harmless because the upsert is idempotent.
- Low: Focus is lost after Enter-save (finding 2).
- Low: `next` falls back to `/categories` for HTMX cell responses (finding 3).
- Low: A stale or forged id in the bulk save yields an invisible 400, with silent drops (finding 4).
- Low: A suggestion could exceed `MAX_AMOUNT_MINOR` for an absurd total (finding 5).
- Low: Unchecked Firefox text selection in a draggable row (build notes).

## Test Coverage Review

Each criterion has tests that would fail without the change: domain parametrized tests, service tests (window, divisor, refunds, repayments, all-or-nothing), route tests (plain, HTMX, 400, 404, 303, 403, `next` fallback), dashboard and Insights tests, a migration cascade test and a browser test. The acceptance tests use `Site` driver methods (`set_budget`, `suggest_budgets`) and add no inline stand-ins, so there is no D-044 issue. Existing tests were edited only for the moved count card, the replaced "no Budgets" test and the new `budgets=[]` argument. No active acceptance assertion was weakened. `.github/workflows/` is unchanged.

## Follow-ups

Candidate follow-up task: harden the budget forms. Add `hx-sync` to the cell, pass `current_url` in the HTMX responses, show a general error for unknown ids in the bulk save and reject mismatched lists, cap suggestions at `MAX_AMOUNT_MINOR`, and restore focus after Enter-save.
