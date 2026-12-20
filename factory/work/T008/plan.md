# Task Plan — T008: Duplicate detection

Task: T008
Run: RUN-2026-12-20-T008-PLAN
Date: 2026-12-20

## Goal

Importing the same statement twice, or overlapping statements, adds nothing new, while genuinely identical purchases on the same day are both kept. The import preview lists the rows it skipped as duplicates, shows `0 to import` for a file with nothing new, and disables the Import button ("Nothing to import") when nothing is left to add.

## Acceptance Criteria

- AT-030 (`test_f03_importing_the_same_statement_twice_adds_nothing`) and AT-031 (`test_f03_identical_purchases_on_the_same_day_are_both_kept`) in `tests/acceptance/test_f03_duplicates.py`: the `@pytest.mark.skip` decorators are deleted and nothing else is edited; both pass.
- Rule: for rows with the same original date, original amount and original description (whitespace-normalised, otherwise exact), N in the upload and M in the database give `max(N - M, 0)` rows to import and `min(N, M)` skipped. N counts identical rows across all files of the upload.
- Comparison uses only `original_*` columns. A transaction whose effective `date`, `amount_minor`, `type` or `merchant` were changed directly in the database still matches on its originals.
- Preview: each file section has a "Duplicates skipped · N" block listing date, description, "Already imported", amount; a pill `N duplicate(s)` (singular for 1); a `0 to import` pill when nothing is new; a section with no new rows and no unreadable lines is collapsed. A stat card "duplicates skipped" sits beside "to import". Visual match with `factory/design/screens/import-preview.png` at 1440 px and a phone (390 px) layout.
- The primary button reads "Nothing to import" and is disabled when the whole preview has nothing to import (already true when `to_import_count == 0`; must stay true now that duplicates are removed from `rows`).
- Confirm re-checks duplicates, imports only the non-duplicate rows, and stores `imported_count` = rows added and `duplicate_count` = rows skipped. A preview whose rows are all duplicates cannot be confirmed (`NothingToImportError`).
- Totals-mismatch warnings still compare the statement's printed totals with all extracted rows, duplicates included.
- `factory/validate all` passes.

PRD acceptance tests turned on: AT-030, AT-031.

## Design

UI (import preview, `/import/preview/{id}`):
- `preview.html`: stat grid becomes four cards on desktop (`md:grid-cols-4`): to import, duplicates skipped (`view.duplicate_count`, label `duplicate skipped` / `duplicates skipped`), unreadable lines, purchases to import. The footer bar text and button logic are unchanged (they read `view.to_import_count`).
- `_file_section.html`: after the "To import" block and before "Couldn't read", add, when `file.duplicates`, a block `<h3>Duplicates skipped · N</h3>` with a table in the same style as `tx_table` but muted. Each row is `<tr data-testid="duplicate-row">` containing `<time datetime>` (date filter), `<span data-testid="description">` (mono), a muted "Already imported" cell, and `<span data-testid="amount">` right-aligned (money filter, tabular). On phones the row is a grid like the existing rows. Add the pill `{{ n }} duplicate(s)` (neutral tone) after the "to import" pill when `file.duplicates`. The `<details open>` condition is unchanged (open only if rows or unreadable lines exist), which gives the collapsed state.
- No inline styles or scripts; colours from existing token classes only.

Service data model (no schema change, no migration):
- `PreviewFile` gains `duplicates: list[PreviewRow]` (default empty). `PreviewView` gains `duplicate_count` (sum of `len(file.duplicates)`). `to_import_count` keeps summing `file.rows`.
- Payload JSON is unchanged: it stores every parsed row under `transactions`.

Domain (`domain/duplicates.py`, pure):
- `normalise_description(text: str) -> str`: `" ".join(text.split())`.
- `RowKey = tuple[dt.date, int, str]` (date, amount_minor, normalised description) and `row_key(date, amount_minor, description) -> RowKey`.
- `duplicate_flags(incoming: Sequence[RowKey], existing: Mapping[RowKey, int]) -> list[bool]`: one flag per incoming row, in order; for each key the first `existing[key]` occurrences are `True`, the rest `False`. Does not mutate `existing`.

Repository (`db/repositories/transactions.py`):
- `original_row_counts(session, first: dt.date, last: dt.date) -> list[tuple[dt.date, int, str, int]]`: `select(original_date, original_amount_minor, original_description, count(id))` where `original_date` between first and last, grouped by the three columns. Uses only `original_*`.

Service (`services/imports.py`):
- `_classify(session, files) -> list[PreviewFile]`: gathers rows of readable files in file order then row order, builds keys, fetches counts for `[min date, max date]` (skipped when no rows), sums counts per normalised key, calls `duplicate_flags`, and returns each file via `dataclasses.replace(file, rows=<new>, duplicates=<skipped>)`. Warnings and `held` are copied through untouched.
- Called by `preview_import` (view only; the payload stores the raw files), `get_preview`, and `confirm_import`.
- `correct_file` keeps working on raw decoded files (`_decode` does not classify), re-encodes raw rows.
- `confirm_import`: `rows` come from the classified files; `duplicate_count = sum(len(f.duplicates))`; raise `NothingToImportError` when no rows.
- Log counts only (for example "Import preview created: ... %d duplicates"); never descriptions or amounts.

No route change is needed: the routes already pass `view` to the templates. No new dependency.

Test driver (`tests/support/site.py`): `read_preview` fills `Preview.duplicates` from elements with `data-testid="duplicate-row"` (a `_duplicate_rows(html)` helper reading `description`, `amount`, the `<time>` pair). This is the "Driver: fill `Preview.duplicates`" item from the task; return types are unchanged.

## Approach

Keep the stored payload as the raw reader output and classify against the database whenever a preview is displayed or confirmed. This makes the result always current (a preview left open while another import is confirmed cannot double-add) and leaves the held-lines correction flow untouched. The counting rule is a small pure function with the PRD examples as unit tests. The database query is a single grouped count over the `(original_date, original_amount_minor, original_description)` index restricted to the upload's date range; descriptions are whitespace-normalised in Python on both sides (SQL cannot do it), so no rows are loaded beyond the grouped counts.

Files affected: `src/spend_tracker/domain/duplicates.py` (new), `src/spend_tracker/db/repositories/transactions.py`, `src/spend_tracker/services/imports.py`, `src/spend_tracker/web/templates/imports/preview.html`, `src/spend_tracker/web/templates/imports/_file_section.html`, `tests/support/site.py`, `tests/acceptance/test_f03_duplicates.py` (decorators only), and new/extended tests. If a new tunable is needed it goes in `domain/thresholds.py`; none is expected.

## Slices

1. Domain: `domain/duplicates.py` (`normalise_description`, `row_key`, `duplicate_flags`) with unit tests in `tests/unit/test_duplicates.py`.
2. Repository: `original_row_counts` in `db/repositories/transactions.py`.
3. Service: `PreviewFile.duplicates`, `PreviewView.duplicate_count`, `_classify`, wiring in `preview_import`, `get_preview` and `confirm_import` (`duplicate_count` stored), logging counts. Unit tests in `tests/unit/test_imports_service.py`.
4. Templates: stat card, per-file duplicates block, `N duplicate(s)` pill, phone layout; check the disabled "Nothing to import" button.
5. Driver and acceptance: `Preview.duplicates` in `tests/support/site.py`; delete the two skip decorators in `test_f03_duplicates.py`; run them.
6. Integration tests (routes, original-column match), screens check of `import-preview`, then `factory/validate all`.

## Test Plan

Unit, `tests/unit/test_duplicates.py` (table-driven):
- N < M, N = M, N > M give the right flags (all skipped, all skipped, only the first M skipped).
- Same description with a different amount, or a different date, is not a duplicate.
- Whitespace differences (double spaces, leading/trailing, tabs) are ignored; different case is not.
- Identical rows across two files of one upload count together (service test below).

Unit, `tests/unit/test_imports_service.py` (in-memory session, `FakePdfExtractor`, `FakeClock`):
- Second preview of the same file: all rows in `duplicates`, none in `rows`, `to_import_count == 0`; confirming it raises `NothingToImportError`.
- Database has 1, upload has 2 identical: 1 skipped, 1 imported; database has 2, upload has 1: 0 imported.
- Two files in one upload with the same row and an empty database: both imported (N counts across files, M = 0); with M = 1 in the database exactly one is skipped, the first in upload order.
- Confirm stores `imported_count` and `duplicate_count` correctly; the stored payload still holds all raw rows; `correct_file` still re-reads correctly on a preview that has duplicates.
- A totals warning is computed over all extracted rows, duplicates included.

Integration, `tests/integration/test_import_routes.py`:
- A transaction whose effective `date`, `amount_minor`, `type` and `merchant` were changed directly in the database is still matched as a duplicate on its original values (and a transaction with the changed values as its originals is not matched).
- Preview HTML for a repeat upload: "Duplicates skipped" heading and count, `N duplicates` pill (and `1 duplicate` singular), `0 to import` pill, file section without the `open` attribute, "Already imported" text, the "Nothing to import" button carries `disabled`. A partly new file shows both blocks and an enabled `Import N transactions` button.
- Confirm of a preview that became all-duplicates in the meantime (another import confirmed first) refuses and saves nothing.
- Existing route tests keep passing; the logging test still shows no descriptions or amounts.

Acceptance: AT-030 and AT-031 enabled and green. Screens: `factory/validate screens` renders `import-preview`; compare with `factory/design/screens/import-preview.png` at desktop and phone width. The design-dataset seeding (`tests/integration/test_design_dataset.py`, `tests/screens/test_screens.py`) is run to check it still seeds.

## Risks

- Existing tests or builders that upload the same statement twice into one database (for example `Builders.import_pdfs`, `seed_design_dataset`, route tests that import a fixture then re-upload) will now see duplicates. Build must check these and fix the test data (distinct rows), never the new rule.
- A fixture with genuinely repeated rows across several statements of one seed would be silently skipped on the second import; the design dataset must use distinct rows or one upload.
- Large histories: the range query is bounded by the upload's date range and grouped in SQL; if an upload spans many years the grouped result is still at most the number of distinct keys in that range.
- Overlapping statements uploaded together (the same row in two files, nothing in the database) import both copies, per the PRD formula. Overlapping statements imported one after the other are handled correctly. This is a deliberate reading of the rule and is recorded as a decision.
- The mockup's "identical purchase · both kept" note is not built; QA should treat its absence as out of scope.

## Decisions

- Duplicates are classified when the preview is shown and again at confirm, from the stored raw rows, never stored in the payload: a stale preview cannot double-add and corrections keep working on all parsed rows.
- When N identical rows meet M in the database, the first M rows in upload order are the skipped duplicates and the rest are imported: the rule fixes only the count, and earlier rows match the older stored ones.
- Identical rows in two files of one upload are not de-duplicated against each other when the database has none (N counts across files, M = 0 adds all N): follows the PRD formula and the task text literally.
- Database counts come from one grouped query over original columns in the upload's date range, with descriptions whitespace-normalised in Python before matching: SQL cannot normalise whitespace and the range uses the index without loading rows.
- The mockup's "identical purchase · both kept" row note and any done-page change are not planned; a "duplicates skipped" stat card and `N duplicates` pills are added as the mockup shows them.
