# Build Record — T046: Select rows and assign a category in bulk

Task: T046
Run: RUN-2026-12-24-T046-BUILD
Date: 2026-12-24
Commit: 91e076c9f3fa9f1295203b64c96d9e7934206449

## Summary

The Transactions page can now tick one row, a page, or every transaction matching the timeframe
and filters, and give them all a category in one change (all five plan slices).

- `services/bulk.py` resolves the selection (ticked ids, or the list's own conditions for all
  matching), refuses anything stale without writing, skips repayments, creates no rule, leaves
  `reviewed` alone, clears resolved `uncategorised` flags and commits once.
- `POST /transactions/bulk-category` answers with a 303 to a same-site `next` carrying the message.
  The list shows it as a toast.
- The list section is `<form id="bulk-form">` with the hidden inputs, row checkboxes, one header
  checkbox and the bar. `app.js` handles ticking, Select all matching, Clear and toast fading.
- No migration and no new dependency.

**One thing the plan did not allow for.** ADR-013 names the category parameter `to`, which a
custom range already uses for its last day. Appending a second `to` to a custom-range address
would have broken the landing page. The names are unchanged: the list route reads the last `to`
as the category when `bulk=moved`, and any earlier one as the range end. This is in the decision
log and is covered by `tests/integration/test_bulk_routes.py` on a custom range.

## Files Changed

- `src/spend_tracker/services/bulk.py` (new)
- `src/spend_tracker/services/transactions.py` (`bulk_choices`)
- `src/spend_tracker/db/repositories/transactions.py` (`matching_rows`, `visible_rows`,
  `set_categories_by_user`)
- `src/spend_tracker/domain/errors.py` (`BulkStaleError`)
- `src/spend_tracker/web/routes/transactions.py`
- `src/spend_tracker/web/templates/transactions/index.html`
- `src/spend_tracker/web/templates/frame.html` (`toasts` block)
- `src/spend_tracker/web/static/js/app.js`
- `CHANGELOG.md`
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f08_bulk_changes.py` (skip decorators only)
- `tests/unit/test_bulk_service.py` (new)
- `tests/integration/test_bulk_routes.py` (new, includes the 20,000-row timing)
- `tests/integration/test_bulk_browser.py` (new)
- `tests/integration/test_hidden_equivalence.py` (bulk assignment added)

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate build` | PASS |
| `factory/validate all` (round 1) | FAIL: format check on one new test file; 30 test failures, all in the new tests; typecheck, build and screens (19 passed) passed; 2681 passed, 32 skipped |
| `factory/validate all` (round 2) | PASS 5/5: test 2711 passed, 32 skipped; screens 19 passed |
| `factory/validate all` (final, on the committed tree) | PASS 5/5: lint, typecheck (274 files), build, test 2712 passed, 32 skipped, screens 19 passed |

The round 1 failures were faults in the new tests: no account to seed categories, a flag without
`created_at`, and reading checkboxes with a parser that skips void elements. Between rounds 1 and
2 the new test files and the F8 file were also run with `uv run pytest`, to find the flag fault.

Skipped: tests pending for later tasks, and the Docker and installer tests, which were not run.

**Screens.** `factory/screens/transactions.png` and `transactions-phone.png` were compared with
the mockups. The differences are the new checkbox column and the phone's Select all line, which
have no mockup. The ticked bar and the message were also checked by eye (phone light, desktop
dark, message light) using temporary screenshots; those lines were removed from the test before
the final run. The images remain as `factory/screens/tmp-bulk-*.png` (git-ignored).

## Acceptance Tests Enabled

All in `tests/acceptance/test_f08_bulk_changes.py`, skip decorator removed, `enabled = true`,
all passing:

- AT-149 a bulk category change teaches nothing
- AT-150 a bulk category change skips repayments and says so
- AT-151 a bulk change happens completely or not at all
- AT-153 the header checkbox selects the page and Clear removes it (browser)
- AT-154 select all matching assigns a category across pages (browser)

AT-152 and the delete browser test stay skipped (T047).

## Standards Additions

- Error `BulkStaleError`: `Nothing was changed. The list may have changed since you selected
  those rows. Select them again.`
- Route `POST /transactions/bulk-category`; service module `services/bulk.py`.
- Template block `toasts` in `frame.html` for server-rendered toasts.
- Hooks `[data-select-all-label]`, `[data-bulk-count]`, `[data-bulk-clear]`,
  `[data-select-matching]`.

## Assumptions and Follow-ups

- T047 can reuse `_resolve` in `services/bulk.py` and adds Delete between Apply and Clear.
- T047's `bulk=deleted` message needs no `to`, so a custom range's `to` is read as usual.
