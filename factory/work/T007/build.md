# Build Record — T007: Column check, statement layouts and totals check

Task: T007
Run: RUN-2026-12-20-T007-BUILD
Date: 2026-12-20

## Summary

Implemented the plan's slices in order.

- **Column check.** Each readable file's "How this statement was read" block now offers "Use the other date column" (only when two dates were seen) and "There is no balance column" (only when a balance column was found). Each is its own POST form to `/import/correct`, with CSRF. A correction re-reads the file from its held text lines. The extractor is not called again, the preview's expiry is unchanged, and only that file changes. The route replies 303 to `/import/preview/{id}#file-{n}`.
- **Stored layouts.** A new `statement_layout` table (Alembic 0005) is keyed by the normalised header signature. On confirm, each corrected file that has a signature upserts its layout, updating only the corrected fields. On upload, the signature is looked up before reading, and a match supplies the `LayoutOverride`. Files with no signature store and match nothing.
- **Totals check.** `check_totals` is a new pure function in `domain/statement_reader/totals.py`. The extracted purchases (sum of `purchase` rows) and credits (sum of `refund` and `repayment` rows) are compared with the printed totals. A difference shows an amber `data-testid="warning"` callout in that file's section, and Confirm stays enabled.
- **Payload.** Each file's held reading is stored under optional keys: `lines`, `signature`, `totals`, `override` and `corrections`. `_decode` uses `.get` with defaults, so hand-built payloads in existing tests (carry-forward) decode as `held=None, warnings=[]`. Warnings are derived on decode and not stored.
- **Driver.** `Site.swap_date_column` is implemented. It reads the swap form with the new `form_with_field` helper and posts it to `/import/correct`.

Deviation from the plan: `corrections` lives on `HeldReading` rather than as a separate public `PreviewFile` field. The template does not need it, and this keeps the public view small. `PreviewFile.warnings` reuses the domain `TotalsMismatch` instead of a separate `TotalsWarning`.

## Files Changed

- `src/spend_tracker/domain/statement_reader/totals.py`: `TotalsMismatch`, `check_totals`.
- `src/spend_tracker/domain/statement_reader/__init__.py`: exports `layout_signature`, `TotalsMismatch`, `check_totals`.
- `src/spend_tracker/db/models.py`: `StatementLayout`.
- `src/spend_tracker/db/migrations/versions/0005_create_statement_layout.py`: new revision.
- `src/spend_tracker/db/repositories/layouts.py`: `find_by_signature`, `upsert`.
- `src/spend_tracker/services/imports.py`: `HeldReading`, `PreviewFile.warnings` and `held`, signature lookup in `_read_one`, `_read_document`, `correct_file`, payload encode and decode, layout upsert in `confirm_import`.
- `src/spend_tracker/web/routes/imports.py`: `POST /import/correct`.
- `src/spend_tracker/web/templates/imports/_file_section.html` and `preview.html`: correction forms, warning callout, `file-{n}` ids.
- `tests/support/site.py`: `Site.swap_date_column`.
- `tests/support/html.py`: `form_with_field`.
- `tests/acceptance/test_f02_import.py`: deleted the two skip decorators and the unused `PENDING_CORRECTION` and `PENDING_TOTALS` constants. No assertion was changed.
- `tests/unit/test_reader_totals_check.py` (new), `tests/unit/test_imports_service.py`, `tests/unit/test_html_helpers.py`, `tests/integration/test_import_routes.py`, `tests/integration/test_migrations.py`: new and extended tests.
- `factory/backlog/acceptance.toml`: AT-025 and AT-026 set to `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (5/5).
  - `lint`: pass. 4 import contracts kept, repo hygiene clean.
  - `typecheck`: pass, 138 source files.
  - `build`: pass.
  - `test`: pass, 804 passed, 54 skipped (pending acceptance tests for later tasks).
  - `screens`: pass, 10 passed, 9 skipped (pending features).
- There were two earlier runs of `factory/validate all`. The first failed on lint (import order, two long lines in a test) and typecheck (the `_count` type in a unit test). I fixed them in one round and the rerun passed.
- I read `factory/screens/import-preview.png` beside the mockup. The correction buttons sit under the reading list and wrap, and the rest of the layout matches. The seeded screen has no totals mismatch, so the warning callout is covered by integration tests only. I did not check the phone-width screenshot by eye; I only confirmed the screens suite passes.

## Acceptance Tests Enabled

- AT-025 `test_f02_date_column_correction_is_remembered_for_the_layout`: skip decorator removed, `enabled = true`, passes.
- AT-026 `test_f02_totals_mismatch_warns_but_can_still_be_imported`: skip decorator removed, `enabled = true`, passes.

## Assumptions and Follow-ups

- "There is no balance column" on a statement whose lines mostly have balances makes the two-amount lines unreadable, as the plan notes. If no line is left, the file shows as unreadable and its held lines are dropped, so the user cannot undo it and must cancel.
- Swapping the date column twice records an explicit `earlier`, which is stored on confirm.
- No new dependencies. No CI changes.

## Standards Additions

- Route `POST /import/correct` (form fields `preview_id`, `file_index`, `correction` of `swap_date` or `no_balance`). Element ids `file-{index}` on each file section's `<details>`.
- Table `statement_layout` (`signature` unique, nullable `date_choice` and `has_balance_column`). Repository location `db/repositories/layouts.py`.
- Test helper `tests.support.html.form_with_field`.
