# Build Record — T047: Delete from a row, and delete many at once

Task: T047
Run: RUN-2026-12-24-T047-BUILD
Date: 2026-12-24
Commit: aae6944

## Summary

The plan is implemented in full.

- Every Transactions row, repayments included, has a Delete button that opens the existing delete question. On phones it sits under the amount.
- The bulk bar has a Delete button. It asks once (a dialog with JavaScript, a page without) through `POST /transactions/bulk-delete/ask`, and `POST /transactions/bulk-delete` deletes the selection in one commit.
- A stale selection deletes nothing, at the question and at the delete. Afterwards the user is on the same timeframe and filters, with a toast giving the count.
- `count_selected` and `delete_selected` are in `services/bulk.py`. The three bulk routes share one selection dependency.
- No data model, CLI, JavaScript, dependency or CI change.

## Files Changed

- `src/spend_tracker/services/bulk.py`
- `src/spend_tracker/web/routes/transactions.py`
- `src/spend_tracker/web/templates/transactions/index.html`
- `src/spend_tracker/web/templates/transactions/_bulk_delete_dialog.html` (new)
- `src/spend_tracker/web/templates/transactions/_bulk_delete_form.html` (new)
- `src/spend_tracker/web/templates/transactions/bulk_delete.html` (new)
- `CHANGELOG.md`
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f08_row_delete.py` (skip decorators and the then-unused `pytest` import and `PENDING` constant removed)
- `tests/acceptance/test_f08_bulk_changes.py` (two skip decorators and the two unused `PENDING_*` constants removed; no assertion changed)
- `tests/unit/test_bulk_service.py`
- `tests/integration/test_bulk_routes.py` (the `bulk=deleted&n=1` unusable case replaced, as the plan says)
- `tests/integration/test_transactions_routes.py`
- `tests/integration/test_bulk_browser.py`

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` (round 1) | FAIL: lint (one new test file needed reformatting) and test (1 failed, 2861 passed, 16 skipped). The failure was a wrong assertion in a new test: after deleting the only row of page 2 the address keeps `page=2` while the list shows page 1. |
| `factory/validate all` (round 2) | PASS 5/5: lint, typecheck (276 source files), build, test (2862 passed, 16 skipped), screens (19 passed) |

The 16 skips are the Docker and installer tests, which were not run here.

Screens: `factory/screens/transactions.png` and `transactions-phone.png` were compared with the mockups. The row button uses the existing icon style. The mockups do not show it, or the bulk bar. The screenshots do not show the bulk bar or the delete question.

## Acceptance Tests Enabled

- AT-146, AT-147, AT-148 (`tests/acceptance/test_f08_row_delete.py`)
- AT-152, AT-155 (`tests/acceptance/test_f08_bulk_changes.py`)

All pass.

## Assumptions and Follow-ups

- The risks listed in the plan remain as accepted there (same count but different rows under "all matching"; reused ids).
- No existing browser test matched the new row labels through an unscoped "Delete" lookup.

## Standards Additions

- Routes `POST /transactions/bulk-delete/ask` and `POST /transactions/bulk-delete`; message parameters `bulk=deleted&n=N`.
- `data-testid="row-delete"`.
