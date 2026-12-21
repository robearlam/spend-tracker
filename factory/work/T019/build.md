# Build Record — T019: Recurring payment price-change check

Task: T019
Run: RUN-2026-12-21-T019-BUILD
Date: 2026-12-21

## Summary

Implemented the plan's slices in order. `flag_batch` now adds a `price_change` flag (params `{"change_percent": <signed int>}`) to a purchase from a merchant whose last three earlier purchases are each 25 to 35 days apart, when the amount differs from the latest earlier charge by more than 10%. The check sits inside the `has_history` block, shares the `existing` pair set (so a second call adds nothing), covers purchases only, and counts earlier rows from the same batch. The recurrence rule and the amount helpers are pure code in `domain/recurring.py` (`similar_amount`, `percent_change`, `group_by_month`, `latest_recurring_amount`, `is_price_change`), with no flag wording. Hits are grouped by percent value, one `add_flags` call per value. No UI, route, template or schema change.

Deviation from the plan, needed to keep earlier tests valid: the shared `_history` helper in `tests/unit/test_review_checks.py` put a merchant on the 10th of every month, which is now a recurring series. A later, much larger purchase from it is a legitimate price change, so six earlier tests failed. The helper now alternates the 10th and the 25th so the merchant is not billed monthly; those tests' assertions are unchanged.

## Files Changed

- `src/spend_tracker/domain/recurring.py` (new)
- `src/spend_tracker/domain/thresholds.py` (RECURRING_MIN_CHARGES, RECURRING_GAP_DAYS_MIN, RECURRING_GAP_DAYS_MAX, PRICE_CHANGE_PERCENT)
- `src/spend_tracker/db/repositories/flags.py` (`merchant_purchase_history`)
- `src/spend_tracker/services/review.py` (`_price_changes`, wiring in `flag_batch`)
- `tests/unit/test_recurring.py` (new)
- `tests/unit/test_review_checks.py` (new price-change tests; `_history` dates alternate)
- `tests/integration/test_review_routes.py` (both chips on a card)
- `tests/acceptance/test_f05_anomalies.py` (skip decorator on AT-055 deleted; the now-unused `import pytest` removed so lint passes; assertions untouched)
- `factory/backlog/acceptance.toml` (AT-055 `enabled = true`)

## Validation Evidence

- `factory/validate all`: first run failed (lint: 6 ruff findings; test: 6 failures from my test data and the `_history` helper). Second run failed on `ruff format` of one file. Final run: RESULT PASS (5/5).
  - `factory/validate lint`: PASS (import-linter 4 kept, 0 broken; repository hygiene clean)
  - `factory/validate typecheck`: PASS (mypy strict, 200 source files)
  - `factory/validate build`: PASS
  - `factory/validate test`: PASS, 1618 passed, 24 skipped (pending F7, F10, and Docker tests)
  - `factory/validate screens`: PASS, 17 passed, 2 skipped (pending F7 insights)
- Three validate rounds used. `test_flag_performance.py` and the statement-count test (`test_the_number_of_statements_does_not_grow_with_the_rows`) pass: the new check adds one query regardless of rows.

## Acceptance Tests Enabled

- AT-055 `test_f05_recurring_payment_price_change_is_flagged` (`tests/acceptance/test_f05_anomalies.py`): skip decorator removed, `enabled = true` in `factory/backlog/acceptance.toml`; passes.

## Assumptions and Follow-ups

- `PENDING_CHECKS` in the acceptance module is now unused but left in place so the acceptance file changes only by the decorator and the unused import.
- A `percent_change` guard: an earlier amount of 0 or less is skipped in the service (`usual <= 0`), because a percentage of zero is undefined.
- A rise of more than 10% shows its rounded percent (a 10.4% change flags and shows 10%), as the plan decided.

## Standards Additions

None.
