# Build Record — T036: Undo puts a whole reviewed group back

Task: T036
Run: RUN-2026-12-22-T036-BUILD
Date: 2026-12-22

## Summary

The group "Marked reviewed" toast now has an Undo. It posts to the new route `POST /review/group/undo` with the ids the save acted on, and sets `reviewed = false` on those still reviewed. Categories, notes and rules are not changed.

A group save that reviews first renames the members' `uncategorised` flags to `uncategorised_kept`, so a later categorising save does not sweep them. A kept flag reads as `Couldn't categorise`, is left out of the import-done bullets and total, and counts as already flagged in `flag_batch`. No migration.

The three slices of the plan were implemented as written.

## Files Changed

- `src/spend_tracker/domain/anomalies.py`: `UNCATEGORISED_KEPT`
- `src/spend_tracker/db/repositories/flags.py`: `keep_uncategorised`, `unreview`, two query changes
- `src/spend_tracker/services/review.py`: `update_group`, `GroupResult.transaction_ids`, `undo_group`, wording map in `_items`
- `src/spend_tracker/web/routes/review.py`: `review_group_undo`, shared `_back_to_review`; `review_undo` moved next to the helper
- `src/spend_tracker/web/templates/review/_group_toast.html`: Undo form and header comment
- `tests/unit/test_review_groups.py`: kept-flag and group-undo tests
- `tests/integration/test_review_group_routes.py`: toast test now checks the Undo form; route tests for undo
- `tests/integration/test_review_browser.py`: group toast test now presses Undo, at 1280 px and 390 px
- `tests/acceptance/test_f05_review_groups.py`: AT-089 skip removed, and the then-unused `import pytest`
- `factory/backlog/acceptance.toml`: AT-089 enabled

## Validation Evidence

`factory/validate all` was run three times.

1. FAIL (4/5): lint, `pytest` imported but unused in the acceptance file. typecheck, build, test (2354 passed, 3 skipped) and screens (19 passed) passed.
2. FAIL (4/5): lint, `ruff format --check` on two test files. The other four passed with the same counts.
3. PASS (5/5), on the committed code:
   - lint: PASS (4 import contracts kept, repository hygiene clean)
   - typecheck: PASS (240 source files, no issues)
   - build: PASS
   - test: PASS, 2354 passed, 3 skipped (the Docker tests, which need `SPEND_TRACKER_DOCKER_TESTS=1`)
   - screens: PASS, 19 passed

Screens: `review.png` and `review-phone.png` were read beside the mockups. This task does not change the cards. The mockups' toast has the Undo at the right, and the group toast uses the same markup as the single-card toast. The screenshots do not show a toast.

## Acceptance Tests Enabled

- AT-089 `tests/acceptance/test_f05_review_groups.py::test_f05_undo_puts_the_whole_group_back`: passes.

## Assumptions and Follow-ups

- Removing `import pytest` from the acceptance file was needed for lint and is recorded in the decision log. No assertion, input or expected text changed.
- As ADR-009 accepts, an undone group shows `Couldn't categorise` on transactions that now have a category.

## Standards Additions

- Route `POST /review/group/undo` (field `transaction_ids`) already appears in the coding standard. Flag code `uncategorised_kept` does too. Nothing new to add.
