# QA Review: T007 Column check, statement layouts and totals check

Run: RUN-2026-12-20-T007-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test with 804 passed and 54 skipped, screens with 10 passed). No blocking issues. The non-blocking issues are listed below.

## Acceptance Criteria Review

1. Correction buttons: met. `_file_section.html` renders "Use the other date column" only when `two_dates_seen` and "There is no balance column" only when `balance_column_found`. Each is its own POST form with a CSRF token. AT-025 and the integration tests cover the effect.
2. Re-read from held lines: met. `correct_file` rebuilds an `ExtractedDocument` from `HeldReading.pages` and never calls the extractor. It replaces only `files[file_index]` and leaves `expires_at` alone. A unit test checks that `fake_pdf.calls` is unchanged.
3. Layout stored on confirm: met. `confirm_import` upserts only for files that have corrections and a non-null signature. The upsert is in the same commit, and the repository updates only non-None fields.
4. Layout applied on upload: met. `_read_one` computes the signature, calls `_stored_override`, and passes it as `layout_override`. The signature is already normalised by the reader. AT-025 passes.
5. Totals check: met. `check_totals` compares the purchases total with purchase rows and the credits total with refund and repayment rows. The warning text matches the plan, uses the `money` filter and has `data-testid="warning"`. Confirm stays enabled. Totals are recomputed after a correction because `_read_document` rebuilds the file. AT-026 passes.
6. Visual: `factory/screens/import-preview.png` beside the mockup shows the same frame, stat cards, file section styling and sticky action bar. The mockup has no column-check panel, so the new correction buttons keep the existing look. The extra mockup content (duplicates) belongs to T008. The warning callout state is not in the seeded screen; it is covered by integration tests only. I did not check the phone-width screenshot.
7. Route guards: met. `/import/correct` goes through the existing auth and CSRF middleware. An expired preview shows the upload page with a 404. A bad index, bad correction value or unreadable file gives 404. Build's tests cover these (the build record lists the parametrised login and CSRF lists).
8. `factory/validate all` passes (reproduced).

Contract check: the acceptance test file diff shows only the two `skip` decorators and the two unused constants removed. No assertion changed. `Site.swap_date_column` in `tests/support/site.py` is a driver and was not a test assertion. `factory/backlog/acceptance.toml` has AT-025 and AT-026 set to enabled. No `.github/workflows/` changes. No packs are used.

## Correctness Pass Findings

1. `services/imports.py` `correct_file` can overwrite a readable file with an unreadable one. Confirmed as behaviour, but not a defect. The plan's Risks section accepts it ("the user sees this immediately in the preview and can cancel. No extra handling"). Recorded as a spec question and non-blocking, and logged in the decision log. Candidate follow-up: keep the prior reading or offer undo.
2. `db/repositories/layouts.py` `upsert` is find-then-insert. Confirmed in theory only. The app is single-user, and a race needs two confirms of two previews at the same moment. Non-blocking.
3. A stored layout cannot be cleared from the UI. Confirmed, but the plan has no such requirement. Non-blocking.
4. `correct_file` does not check server-side that a correction applies. Confirmed. A crafted POST (the user's own session, with CSRF) could store a `date_choice` for a file with one date column. The effect is limited to that header signature, and the buttons are hidden in the UI. Non-blocking.
5. Template attribute spacing. Confirmed. `_file_section.html` has `<details id="file-{{ file_index }}"data-testid="file-section"` and `{% set has_lines =file.unreadable_lines ... %}`. Browsers recover from the missing space (a parse error that is tolerated), and Jinja accepts the `set`. The tests and screens pass. Cosmetic, fix it in the follow-up. Non-blocking.
6. Totals credits sum treats all non-purchase rows as credits. Rejected. The only transaction types are purchase, refund and repayment, so "non-purchase" equals the plan's refund plus repayment (decision 4). Fees and interest are purchases. The check is advisory only.

## Issues

1. Low, non-blocking: missing whitespace between `id="file-N"` and `data-testid` in `src/spend_tracker/web/templates/imports/_file_section.html`, plus `{% set has_lines =file...`. It works in browsers and tests.
2. Medium, non-blocking (spec question): a correction that yields no transactions leaves the file unreadable with no undo (`correct_file` in `src/spend_tracker/services/imports.py`). Accepted by the plan's Risks.
3. Low, non-blocking: `correct_file` does not validate that the correction applies to the file (two dates seen, balance column found). Only the user's own session can cause it.
4. Low, non-blocking: no UI to clear or edit a stored layout, and `layouts.upsert` is find-then-insert on a unique key.

## Test Coverage Review

- Each criterion has a test that would fail without the change: the `check_totals` unit tests (`tests/unit/test_reader_totals_check.py`), service unit tests for round trip, old payload shapes, warnings and layouts, the integration tests in `tests/integration/test_import_routes.py`, the migration test and AT-025 and AT-026.
- The new tests use the shared fakes (`fake_pdf`, `FakeClock`). I found no new inline stand-in of an internal interface.
- The totals warning callout has no screenshot, and the phone layout was not checked by eye (see criterion 6).

## Follow-ups

Candidate follow-up task (non-blocking cleanups): fix the template attribute whitespace; make `correct_file` keep the previous reading (or offer undo) when the re-read yields no transactions; validate server-side that a correction applies; make `layouts.upsert` tolerate a concurrent insert; consider a way to clear a stored layout.
