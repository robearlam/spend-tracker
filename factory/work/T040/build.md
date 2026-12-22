# Build Record — T040: Hidden transactions are counted nowhere, with Hide in the edit drawer

Task: T040
Run: RUN-2026-12-23-T040-BUILD
Date: 2026-12-23
Commit: f6008fd

## Summary

All five slices of the plan are implemented.

- Revision `0011` adds `transaction.hidden` (not null, server default false).
- `db/repositories/visibility.py` defines `VISIBLE` and `HIDDEN`; every query in the plan's table uses `VISIBLE`, and `undo_reviewed` now reads through `get_transaction`.
- `services/hidden.py::hide` and `POST /transactions/{id}/hide` hide a transaction.
- The edit drawer and edit page have a Hide button that submits its own form (`csrf_token`, `next`).
- `CHANGELOG.md` has an Unreleased line.

No template change was needed for the empty states. No new dependency and no CI change.

The equivalence test was checked to bite: with `VISIBLE` removed from `billed_in_month` in `recurring_candidate_charges` it failed (`KeyError: 'NETFLIX.COM'` while building insights). The filter was then restored.

The task names no mockup. The `transaction-edit` screenshot was read: the footer shows Delete and Hide on the left, Cancel and Save on the right. The 390 px layout is asserted by a browser test.

## Files Changed

Source:

- `src/spend_tracker/db/models.py`
- `src/spend_tracker/db/migrations/versions/0011_add_transaction_hidden.py` (new)
- `src/spend_tracker/db/repositories/visibility.py` (new)
- `src/spend_tracker/db/repositories/transactions.py`
- `src/spend_tracker/db/repositories/reports.py`
- `src/spend_tracker/db/repositories/insights.py`
- `src/spend_tracker/db/repositories/flags.py`
- `src/spend_tracker/services/hidden.py` (new)
- `src/spend_tracker/services/settings.py`
- `src/spend_tracker/services/review.py`
- `src/spend_tracker/web/routes/transactions.py`
- `src/spend_tracker/web/templates/transactions/_edit_form.html`
- `CHANGELOG.md`

Tests and factory:

- `tests/unit/test_hidden_service.py` (new)
- `tests/integration/test_hidden_equivalence.py` (new)
- `tests/integration/test_hide_routes.py` (new)
- `tests/integration/test_migrations.py`
- `tests/integration/test_upgrade.py` (the row insert moved into a helper shared by both upgrade tests)
- `tests/integration/test_transaction_details_browser.py`
- `tests/acceptance/test_f06_hidden_not_counted.py`
- `factory/backlog/acceptance.toml`
- `factory/decisions.md`

## Validation Evidence

First `factory/validate all` (round 1): FAIL, 3 of 5 passed.

- lint: FAIL (two files needed formatting)
- typecheck: FAIL (two errors in the new tests)
- build: PASS
- test: PASS, 2450 passed, 26 skipped
- screens: PASS, 19 passed

After fixing those, final `factory/validate all`: PASS, 5 of 5.

- lint: PASS (4 import contracts kept, repository hygiene clean)
- typecheck: PASS (no issues in 257 source files)
- build: PASS
- test: PASS, 2450 passed, 26 skipped, 1 warning (Starlette's `httpx` deprecation). The performance tests are part of this run. The Proxmox installer tests are among the skips: they need Docker and were not run here.
- screens: PASS, 19 passed

## Acceptance Tests Enabled

All in `tests/acceptance/test_f06_hidden_not_counted.py`, skip decorators removed and `enabled = true` set in `factory/backlog/acceptance.toml`; all pass.

- AT-109 `test_f08_hide_from_the_edit_drawer_takes_it_off_the_list`
- AT-110 `test_f06_the_list_and_dashboard_leave_a_hidden_transaction_out`
- AT-111 `test_f06_importing_again_lists_a_hidden_transaction_as_a_duplicate`
- AT-112 `test_f06_the_dashboard_opens_on_the_latest_month_with_a_visible_transaction`
- AT-113 `test_f06_a_hidden_recurring_payment_leaves_insights`
- AT-114 `test_f06_the_csv_export_leaves_a_hidden_transaction_out`
- AT-115 `test_f06_a_hidden_transaction_stays_hidden_after_a_restart`
- AT-116 `test_f06_a_hidden_transaction_stays_part_of_its_import`
- AT-117 `test_f05_later_checks_ignore_hidden_transactions`
- AT-118 `test_f07_budgets_ignore_hidden_transactions`

## Assumptions and Follow-ups

- The plan said to edit only the decorators. The file's `import pytest` became unused once all ten were gone and lint rejects it, so it was removed too (recorded in `factory/decisions.md`). `PENDING` stays, as the plan says.
- `HIDDEN` has no caller until T042.
- With everything hidden there is no way back in the UI until T042 adds the hidden view, as the plan expects.

## Standards Additions

- Test id `transaction-hide` (Hide button in the edit drawer and edit page); form id `hide-form`.
- Service module `services/hidden.py`; route `POST /transactions/{id}/hide`.
- `tests/integration/test_hidden_equivalence.py` is the equivalence test a new visible-only read is added to (`_snapshot`).
