# Build Record — T041: Hide, Hide all and Undo on the Review page

Task: T041
Run: RUN-2026-12-23-T041-BUILD

## Summary

- Review now has **Hide** on a single card, **Hide** on each group row and **Hide all** on a group card. None asks for confirmation.
- `POST /review/hide` and `POST /review/hide/undo` are declared before the `/review/{transaction_id}` routes. A hide over HTMX answers like a reviewing save (toast, swapped card, `HX-Trigger`, empty state or reload note).
- The toast says what was hidden. Its **Undo** unhides exactly those ids.
- `hidden.hide_rows` and `hidden.unhide` are new. `hide_transactions` now returns the changed rows with `RETURNING`. `review._signed` is now the public `signed_amount`.
- No migration, no JavaScript change, no new dependency, no CI change.

Deviation from the plan: on a group card the row Hide forms come **before** the save form in the markup. The plan puts them inside each row, which is above the save form, and also says the save form stays first; both cannot hold. The row placement was kept (decision logged). On a single card the save form is first. No test or driver depends on the order.

## Files Changed

- `src/spend_tracker/db/repositories/transactions.py` (`HiddenRow`, `hide_transactions`, `unhide_transactions`)
- `src/spend_tracker/services/hidden.py` (`HideResult`, `hide_rows`, `hide`, `unhide`)
- `src/spend_tracker/services/review.py` (rename to `signed_amount`)
- `src/spend_tracker/web/routes/review.py` (two routes)
- `src/spend_tracker/web/templates/macros/hide.html` (new)
- `src/spend_tracker/web/templates/review/_card.html`, `_group.html`, `_reviewed.html` (comment only)
- `src/spend_tracker/web/templates/review/_hidden_toast.html` (new)
- `tests/unit/test_hidden_service.py` (added tests; existing ones unedited)
- `tests/integration/test_review_hide_routes.py` (new)
- `tests/integration/test_review_browser.py` (two browser tests added)
- `tests/acceptance/test_f05_hide_review.py` (skip decorators and unused `import pytest` removed)
- `factory/backlog/acceptance.toml`, `factory/decisions.md`

`tests/integration/test_review_group_routes.py` needed no change.

## Validation Evidence

| # | Command | Result |
|---|---|---|
| 1 | `factory/validate build` | PASS |
| 2 | `factory/validate all` | FAIL 3/5: lint (PT018) and 1 test, both in the new integration test file (form-order assertion); 2492 passed, 21 skipped; typecheck, build, screens PASS |
| 3 | `factory/validate all` (fix round 1) | FAIL 3/5: same two failures, because the fix to the assertion did not apply |
| 4 | `factory/validate all` (fix round 2) | FAIL 4/5: ruff format on the new test file; test 2493 passed, 21 skipped; screens 19 passed |
| 5 | `factory/validate all` (fix round 3) | **PASS 5/5**: lint (4 import contracts kept, hygiene clean), typecheck (258 files), build, test 2493 passed, 21 skipped, screens 19 passed |

The skips are the pending F6 hidden-view acceptance tests and the Docker and installer tests, which were not run here.

Screenshots `factory/screens/review.png` and `review-phone.png` were read. The Hide controls sit as the plan describes at desktop and phone width. The mockup `factory/design/screens/review.png` has no Hide control, so there is nothing to compare them with. The phone browser test checks 44 px targets and no horizontal scroll.

## Acceptance Tests Enabled

- AT-119, AT-120, AT-121, AT-122, AT-123 (`tests/acceptance/test_f05_hide_review.py`), `enabled = true`, all passing. Assertions unchanged.
- AT-054 to AT-060 and AT-082 to AT-089 pass unedited.

## Assumptions and Follow-ups

- The unused `PENDING` constant stays in the acceptance file, since the plan allows no other change there.
- As the plan notes, two quick presses on two rows of one group can leave the second response aimed at a replaced card. The server state is right and a reload shows it.

## Standards Additions

- Routes: `POST /review/hide` (`transaction_ids`, `page`) and `POST /review/hide/undo` (`transaction_ids`).
- `data-testid`: `review-hide`, `review-hide-all`.
- Macro: `templates/macros/hide.html` (`hide_form`); toast `review/_hidden_toast.html`.
- Service functions: `hidden.hide_rows`, `hidden.unhide`; `review.signed_amount`.
