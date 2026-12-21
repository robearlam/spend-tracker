# Build Record — T026: Statement reader and column-correction edge cases

Task: T026
Run: RUN-2026-12-21-T026-BUILD
Commit: 5a4402b

## Summary

All eight slices of the plan are done, in order, with the reader defects reproduced by failing unit tests before the fix.

- Reader, zero-decimal: a trailing whole-number run counts at most two amounts (new `MAX_TRAILING_WHOLE_AMOUNTS = 2` in `thresholds.py`), and a whole number with a leading zero is never an amount. Foreign whole numbers are still kept so they stay out of the description.
- Reader, totals: the bare-label fallback needs exactly one fallback label on the line, no match of the other label, and takes the first own-currency amount after the label. `Total ...` patterns are unchanged.
- Tables: `PdfplumberExtractor` reads all text lines first and calls `extract_tables()` only when no line is header-like. `_is_header` is now the public `is_header_line` (exported from `statement_reader`), shared with the signature.
- Corrections: new `CorrectionError` family (`CorrectionNotApplicableError`, `EmptyRereadError`) in `domain/errors.py`. `correct_file` refuses `swap_date` without `two_dates_seen` and `no_balance` without `balance_column_found`, and an empty re-read raises before anything is saved. Both answer 400 and re-render the preview with a `correction-notice` callout in that file's section.
- Layout: `layouts.upsert` is one `INSERT ... ON CONFLICT (signature) DO UPDATE` with `coalesce`; new `delete_by_signature`. `PreviewFile.layout_stored` is set in `get_preview`; new `clear_layout` service and `POST /import/layout/clear` (303 to `#file-N`), with a "Forget this statement layout" button shown only when a layout is stored.
- Template whitespace slips fixed (`{% set has_lines = ... %}`, `id="file-N" data-testid=...`).
- Screens: the December design statement gains a line identical to a November one, so `import-preview` shows `Duplicates skipped` and the `1 duplicate` pill. Rows to import stay at 10. I viewed `factory/screens/import-preview.png` beside the mockup: the duplicates block, pill and count card are present and the layout matches.

No schema change, no Alembic revision, no new dependency, no CI change.

## Files Changed

Source:
- `src/spend_tracker/domain/statement_reader/amounts.py`, `totals.py`, `layout.py`, `__init__.py`
- `src/spend_tracker/domain/thresholds.py`, `src/spend_tracker/domain/errors.py`
- `src/spend_tracker/pdf/extractor.py`
- `src/spend_tracker/db/repositories/layouts.py`
- `src/spend_tracker/services/imports.py`
- `src/spend_tracker/web/routes/imports.py`
- `src/spend_tracker/web/templates/imports/_file_section.html`

Tests:
- `tests/unit/test_reader_amounts.py`, `tests/unit/test_reader_period_totals.py`
- `tests/unit/test_imports_service.py` (the old `test_no_balance_on_a_statement_with_balances_leaves_the_file_unreadable` is replaced by the keep-previous-reading test, because that behaviour is exactly what criterion 4 changes; plus not-applicable, repeat, `layout_stored` and `clear_layout` tests)
- `tests/integration/test_pdfplumber_extractor.py`, `tests/integration/test_statement_layouts.py` (new), `tests/integration/test_import_routes.py`
- `tests/integration/test_design_dataset.py`, `tests/support/builders.py`, `tests/screens/test_screens.py`

No acceptance test file changed (`git diff --stat tests/acceptance` is empty). `tests/support/statements.py` needed no change.

## Validation Evidence

Targeted runs while building (each passed after its fix):
- `uv run pytest tests/unit/test_reader_amounts.py tests/unit/test_reader_period_totals.py`: failed first on the three JPY cases (3 failed, 84 passed), then all passed after the `amounts.py` change.
- `uv run pytest tests/integration/test_pdfplumber_extractor.py`: 13 passed.
- `uv run pytest tests/integration/test_statement_layouts.py tests/unit/test_imports_service.py`: 53 passed in the final run.
- `uv run pytest tests/integration/test_import_routes.py tests/acceptance`: 134 passed, 12 skipped (Docker and pending F10, as before).

Final, after the last edit:
- `factory/validate all`: RESULT PASS (5/5)
  - lint: PASS (ruff, ruff format, lint-imports 4 kept 0 broken, bandit, repo hygiene clean)
  - typecheck: PASS (mypy strict, 225 files)
  - build: PASS
  - test: PASS, 2090 passed, 12 skipped
  - screens: PASS, 19 passed

Earlier `validate all` runs failed lint (a 101-character line, then a ruff-format line wrap) and typecheck (an Optional narrowing in `correct_file` and an untyped `json.loads` in a test helper). All were fixed in this pass; 3 rounds were not exceeded.

Carry-forward check: no existing integration test posted an inapplicable `/import/correct` and expected 303 (checked by running `test_import_routes.py` and the acceptance suite unchanged apart from the tests listed above), so nothing needed reporting there.

## Acceptance Tests Enabled

None: the task's `Acceptance tests:` line is "None", so `factory/backlog/acceptance.toml` is unchanged. AT-020 to AT-031 run and pass with no assertion edited.

## Assumptions and Follow-ups

- Leading-zero codes are dropped before the two-amount cap is applied, so `0042  1,235  98,000` still reads the amount and balance. The known limit stays: `1,235  1234` (amount, then a four-digit code, no balance) reads as amount plus balance; "There is no balance column" fixes it.
- The totals fallback takes the first amount after the label, so `Credits  $15.00  $99.00` gives 1500.
- `upsert` and `delete_by_signature` call `session.expire_all()` after the core statement so a layout loaded earlier in the same unit of work is not stale (logged as a decision).
- `clear_layout` re-reads before deleting, so a refused or empty re-read changes nothing (logged as a decision).
- The race test uses two sessions on one SQLite file that both look up the signature before either writes, then upsert in turn. It reproduces the old read-then-insert failure but is sequential, not truly parallel threads.
- The tables-skip rule is looser than the signature rule, as the plan's Risks note: a statement whose only header-like line follows its dated lines gets no signature.

### Standards Additions

- `data-testid="correction-notice"`: the warning callout in a file section of the import preview.
- Route `POST /import/layout/clear` (form fields `preview_id`, `file_index`).
- Error classes `CorrectionError`, `CorrectionNotApplicableError`, `EmptyRereadError` and the messages `That correction doesn't apply to this statement` and `That change would leave no transactions, so the previous reading was kept`.
- Constant `MAX_TRAILING_WHOLE_AMOUNTS` in `domain/thresholds.py`.
