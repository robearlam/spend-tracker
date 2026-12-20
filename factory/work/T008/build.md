# Build Record — T008: Duplicate detection

Task: T008
Run: RUN-2026-12-20-T008-BUILD
Date: 2026-12-20

## Summary

Implemented duplicate detection as planned. A pure domain module (`domain/duplicates.py`) holds the counting rule: for N identical uploaded rows against M stored, the first M in upload order are duplicates. A repository query (`original_row_counts`) returns grouped counts over the `original_*` columns for the upload's date range. The import service classifies rows when a preview is shown (`preview_import`, `get_preview`) and again at `confirm_import`, which stores `imported_count` and `duplicate_count` and raises `NothingToImportError` when every row is a duplicate. The stored payload keeps all raw rows, so corrections and totals warnings are unaffected. The preview templates gain a "duplicates skipped" stat card (four-column grid), a per-file "Duplicates skipped · N" block, and an `N duplicate(s)` pill. The "Nothing to import" disabled button already followed `to_import_count`. The test driver fills `Preview.duplicates`.

Four existing tests re-uploaded a confirmed statement and now saw duplicates. I fixed their test data (second upload uses a different merchant word), not the rule.

Assumptions and follow-ups:
- The screens test dataset has no duplicates, so the screenshot shows `0 duplicates skipped` and no duplicates block. The layout, four stat cards and pills match the mockup. I did not build the mockup's "identical purchase · both kept" note (out of scope per plan).
- Standards Additions: `data-testid="duplicate-row"` (preview duplicate rows).

## Files Changed

- `src/spend_tracker/domain/duplicates.py` (new)
- `src/spend_tracker/db/repositories/transactions.py` (`original_row_counts`)
- `src/spend_tracker/services/imports.py` (`PreviewFile.duplicates`, `PreviewView.duplicate_count`, `_classify`, wiring, logging counts)
- `src/spend_tracker/web/templates/imports/preview.html`, `src/spend_tracker/web/templates/imports/_file_section.html`
- `tests/support/site.py` (`_duplicate_rows`, `Preview.duplicates`)
- `tests/acceptance/test_f03_duplicates.py` (skip decorators and the now unused import/constant removed; assertions untouched)
- `tests/unit/test_duplicates.py` (new), `tests/unit/test_imports_service.py`, `tests/integration/test_import_routes.py` (new duplicate tests; test data fixes for four tests)
- `factory/backlog/acceptance.toml` (AT-030, AT-031 enabled)

## Validation Evidence

- `factory/validate all`: PASS (5/5). Final run:
  - lint: PASS (4 import contracts kept)
  - typecheck: PASS (140 source files)
  - build: PASS
  - test: PASS, 832 passed, 52 skipped
  - screens: PASS, 10 passed, 9 skipped; `factory/screens/import-preview.png` compared with the mockup
- An earlier run had 4 failures (tests re-importing the same statement) and 2 line-length lint errors; both fixed in this pass.

## Acceptance Tests Enabled

- AT-030 `test_f03_importing_the_same_statement_twice_adds_nothing`: passing
- AT-031 `test_f03_identical_purchases_on_the_same_day_are_both_kept`: passing
