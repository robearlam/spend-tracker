# T013 — Import history, delete an import, and CSV export
Epic: E4
Milestone: M1
Depends on: T009, T006
Size: M
Priority: 90
Acceptance tests: AT-050

## Summary

An Import history page lists every import and lets the user delete one with all its transactions, so a statement can be imported again. Settings gains "Export all transactions as CSV" as the user's own backup.

Design: `factory/design/screens/import-done.png` and `settings.png` for the components; the history page has no mockup, so it follows the design standard and reuses the table, card and confirm-dialog components.

## Scope

In scope:
- **Import history** (`/import/history`, linked from the Import page): date and time, file names, statement period if found, imported count, duplicates skipped. **Delete this import** asks `Delete this import and its 52 transactions? This can't be undone.` and then deletes every transaction of that import with its edits and notes (the foreign key cascade), keeping learned rules, merchant aliases, categories and the statement layouts. The statement can be imported again.
- **CSV export** on Settings: streams every transaction with its effective values and its original values, in the account's currency formatting for display columns and exact decimals for amounts; cells starting with `=`, `+`, `-` or `@` are prefixed with `'` against formula injection (ADR-004). A test checks the injection escaping.
- **Driver**: implement `Site.import_history` and `Site.delete_import`.

Out of scope: review flags cleared on delete (M2 adds `flag` rows with a cascade; the delete here must not need to know about them).

## Acceptance Criteria

- [ ] AT-050 is enabled (skip decorator deleted, nothing else changed) and passes.
- [ ] The history page and its confirm dialog follow the design standard and the existing components at desktop and phone width (no screen mockup exists; the reviewer checks it against `design-standard.md`).
- [ ] Integration tests: both routes need login; delete needs CSRF; deleting an unknown import is a 404; the CSV has the expected header, one row per transaction, exact amounts, and escaped formula cells.
- [ ] Deleting an import leaves other imports' transactions untouched.
- [ ] `factory/validate all` passes.

## Notes

- Import history counts come from `import_batch`; do not recount live, so edits and later deletions do not rewrite history except through Delete.
