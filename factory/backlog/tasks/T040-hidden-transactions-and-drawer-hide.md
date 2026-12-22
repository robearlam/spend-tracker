# T040 — Hidden transactions are counted nowhere, with Hide in the edit drawer
Epic: E14
Milestone: M6
Depends on: None
Size: L
Priority: 100
Acceptance tests: AT-109, AT-110, AT-111, AT-112, AT-113, AT-114, AT-115, AT-116, AT-117, AT-118

## Summary

The user presses **Hide** in the edit drawer and the transaction is treated as if it did not exist everywhere except duplicate detection, its import and category, merchant and rule changes (PRD 004, ADR-011).

## Scope

In scope: revision `0011` (`transaction.hidden`); `VISIBLE` and `HIDDEN` in `db/repositories/visibility.py`; `VISIBLE` in every query in ADR-011's "Visible only" table; `services/hidden.py` (hide ids); `POST /transactions/{id}/hide`; the Hide button in the drawer and in the no-JavaScript edit page.

Out of scope: Hide on Review (T041); the hidden view and Unhide (T042); bulk selection; hiding on the import preview; any change to Delete.

## Acceptance Criteria

- The migration adds `hidden` (not null, default false); existing rows are not hidden; the migration test matches the models.
- Every visible-only read in ADR-011's table uses `VISIBLE`, subqueries included. Every "included" query is unchanged.
- One integration test builds the same data twice (rows hidden in one, deleted in the other) and asserts equal results from every visible-only read: list and summary, dashboard, insights, budgets and suggestions, Review and unreviewed count, Settings' count and date range, import-done, CSV, and the flags of a later import.
- Separate tests cover each "included" item: duplicates, import deletion and its count, category move and delete counts, merchant rename and its count, rule re-categorisation and its count. The counts on Categories & Rules still include hidden rows.
- The drawer's Hide form posts `csrf_token` and `next` to `/transactions/{id}/hide`, needs no confirmation, shows no toast, returns where Delete would, and works without JavaScript. Unsaved typing is discarded. Category, note, reviewed state, rules and flags are unchanged.
- A hidden transaction's edit, save, revert, delete and review-save addresses answer 404; hiding an unknown or already hidden id answers 404. Missing CSRF is 403; unauthenticated redirects to login.
- The import-done page renders when every row of an import is hidden. With everything hidden, the dashboard, list and insights show their no-data states.
- The existing 20,000-transaction performance tests still pass.
- Controls follow the design standard (tokens only, usable at phone width).
- `CHANGELOG.md` has an entry under Unreleased.
- AT-109 to AT-118 are enabled and pass; all earlier acceptance tests pass unedited.

## Notes

The driver (`tests/support/site.py`) is already written: `hide_from_drawer` reads the form with that `action`. AT-116 reads `data-testid="spend-added"` and `delete-import-question`, which exist.
