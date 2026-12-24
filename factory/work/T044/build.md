# Build Record — T044: Delete on the Review page's cards

Task: T044
Run: RUN-2026-12-24-T044-BUILD
Date: 2026-12-24

## Summary

All four plan slices are done, as planned.

- Single cards and group rows have **Delete**, and group cards have **Delete all**. Each sits just before its Hide button.
- `POST /review/delete/ask` only asks (dialog over HTMX, a page otherwise). `POST /review/delete` permanently deletes the ids that are still open, in one commit.
- `delete_visible` in the transactions repository knows nothing about Review, so T047 can reuse it.
- The Transactions delete question now uses the shared `delete_summary` macro; its markup is unchanged.
- `app.js` closes the dialog after a successful delete or a 404, and returns focus to the button that opened it.

## Files Changed

- `src/spend_tracker/db/repositories/transactions.py`
- `src/spend_tracker/services/review.py`
- `src/spend_tracker/web/routes/review.py`
- `src/spend_tracker/web/static/js/app.js`
- `src/spend_tracker/web/templates/macros/delete.html` (new)
- `src/spend_tracker/web/templates/review/`: `_card.html`, `_group.html`, `_reviewed.html` (comment), `index.html`; new `_delete_form.html`, `_delete_dialog.html`, `_deleted_toast.html`, `delete.html`
- `src/spend_tracker/web/templates/transactions/_delete_form.html`
- `CHANGELOG.md`, `factory/backlog/acceptance.toml`
- `tests/unit/test_review_delete_service.py` (new), `tests/integration/test_review_delete_routes.py` (new), `tests/integration/test_review_browser.py`, `tests/acceptance/test_f05_review_delete.py` (skip decorators removed only)

## Validation Evidence

| Run | Command | Result |
|---|---|---|
| 1 | `factory/validate all` | FAIL 4/5: `ruff format --check` on the new route test. typecheck, build, test (2784 passed, 21 skipped) and screens (19 passed) passed. |
| 2 | `factory/validate all` | PASS 5/5: lint, typecheck (276 files), build, test (2784 passed, 21 skipped, 1 warning), screens (19 passed). |

The four skips shown in the output are installer tests that need Docker (`SPEND_TRACKER_INSTALLER_TESTS=1`) and did not run here.

I compared `factory/screens/review.png` and `review-phone.png` by eye: the new buttons fit at both widths. There is no mockup for these controls.

## Acceptance Tests Enabled

AT-133, AT-134, AT-135, AT-136, AT-137, AT-138, AT-139 (`tests/acceptance/test_f05_review_delete.py`), all passing.

Assumptions and follow-ups:

- The full question page has the browser tab title "Delete from Review"; the plan did not name one.
- No CI changes, no new dependency, no migration, no standards additions.
