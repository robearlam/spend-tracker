# Task Plan — T026: Statement reader and column-correction edge cases

Task: T026
Run: RUN-2026-12-21-T026-PLAN
Date: 2026-12-21

## Goal

The statement reader stops mis-reading two known edge cases (a store code after a zero-decimal amount; a stray footer number taken as the statement total). A column correction in the import preview can no longer leave the user with an empty preview, an inapplicable correction is refused with a message, the stored layout is saved race-safely and can be cleared from the preview, and the `import-preview` screen shows the duplicates block. No new statement layout and no change to duplicate behaviour.

## Acceptance Criteria

PRD acceptance tests turned on: none (task has "Acceptance tests: None"). AT-020 to AT-031 must still pass with no assertion edited.

1. Reader, zero-decimal: for a JPY user, a trailing whole-number run counts at most two amounts (the amount and a balance), taking the first two of the run. A third whole number after them (a store code) is not an amount. A whole number with a leading zero (`0042`) is never an amount. Existing cases in `test_reader_amounts.py` (`1,235  98,000`, `1235`, store number inside the description) keep passing.
2. Reader, totals: the bare-label fallback (`Purchases`/`Debits`, `Credits`) is used only on a line holding exactly one fallback label, and takes the first own-currency amount after that label. A footer line such as `Purchases and credits ... $10.00  $20.00` (two labels, two numbers) yields no total. The `Total purchases` / `Total credits` patterns behave as today.
3. Reader, tables: `PdfplumberExtractor` calls `page.extract_tables()` only when no page's text lines contain a header-like line. With a text header it is never called.
4. Empty re-read: when a correction re-reads a file to no transactions, the stored preview is unchanged (rows, interpretation, override and corrections kept), and the preview page shows, in that file's section, the message `That change would leave no transactions, so the previous reading was kept` with status 400.
5. Inapplicable correction: `swap_date` is refused unless the file's interpretation has `two_dates_seen`; `no_balance` is refused unless `balance_column_found`. Refusal changes nothing, shows `That correction doesn't apply to this statement` in the file's section, status 400. A bad index, unknown correction, unreadable file or file held without lines stays a 404 (existing tests).
6. Layout upsert: `layouts.upsert` is a single `INSERT ... ON CONFLICT (signature) DO UPDATE`, a field passed as None keeps the stored value. Two sessions upserting one signature leave exactly one row, no `IntegrityError`.
7. Clear layout: when a stored layout exists for a file's signature, its section shows a "Forget this statement layout" button (own POST form, CSRF, works without JS). Pressing it deletes the stored row, re-reads the file with no override and no corrections, and redirects (303) to `/import/preview/<id>#file-N`. The button is absent when no layout is stored.
8. `_file_section.html` whitespace fixed: `{% set has_lines = ... %}` and `id="file-N" data-testid=...`.
9. `factory/validate screens` shows the duplicates block (`Duplicates skipped`, the `1 duplicate` pill) on `import-preview`.
10. `factory/validate all` passes.

## Design

### UI (import preview, `imports/_file_section.html` and `preview.html`)
- Notice: a warning callout (same markup as the totals warning: `bg-ui-warning-soft`, alert icon, `text-ui-warning`, `data-testid="correction-notice"`) at the top of the file section's body, rendered when `notice_file == file_index`. Context vars `notice` and `notice_file` come from the route.
- "Forget this statement layout" button: secondary small button in the same row as the correction buttons, shown when `file.layout_stored`. Same form macro style as `correction_form` (hidden `csrf_token`, `preview_id`, `file_index`), posting to `/import/layout/clear`. The correction row's condition becomes `file.held and (two_dates_seen or balance_column_found or file.layout_stored)`.
- No colours or classes outside existing tokens; no inline styles or scripts.

### HTTP
- `POST /import/correct` (existing): on `CorrectionError` (below) re-render `imports/preview.html` with status 400 and `notice`/`notice_file`. Other `SpendTrackerError` -> unchanged (upload page, 404). `LookupError` -> 404 unchanged.
- `POST /import/layout/clear` (new, form fields `preview_id`, `file_index`): success -> 303 to `/import/preview/{id}#file-{n}`; expired -> upload page 404 like `correct`; bad index / unreadable / no held lines -> 404. Covered by the CSRF middleware like every POST.
- The route's preview rendering is factored into one helper used by `preview_page` and the 400 path.

### Data model
- No schema change, no migration. `statement_layout.signature` is already `unique`, which `ON CONFLICT` relies on.

### Service surface (`services/imports.py`)
- `PreviewFile` gains `layout_stored: bool = False`, set in `get_preview` (via `layout_store.find_by_signature` for each readable file with a signature). Not persisted in the payload.
- `correct_file(...)` keeps its signature; it now raises `CorrectionNotApplicableError` or `EmptyRereadError`, both subclasses of `CorrectionError(SpendTrackerError)` in `domain/errors.py`.
- New `clear_layout(session, clock, preview_id, file_index) -> None`.

## Approach

All fixes are small and local; no new dependency.

**Reader (`domain/statement_reader/amounts.py`)**: in `_drop_loose_whole_numbers`, build the trailing run as today, then for a zero-decimal currency keep only the first `MAX_TRAILING_WHOLE_AMOUNTS` (2, new constant in `domain/thresholds.py`, comment "amount plus running balance") tokens of the run and drop any whole number with a leading zero. Foreign whole numbers are still kept as today so they stay out of the description. Build must first reproduce the defect with a failing unit test (a JPY line like `EXAMPLE SHOP TOKYO  1,235  98,000  1234`, and one with `0042`) before changing code. Known limit: `1,235  1234` (amount, then a four-digit code, no balance) is indistinguishable from amount plus balance; the user fixes it with "There is no balance column".

**Totals (`totals.py`)**: split `_first_amount` into the `Total ...` pass (unchanged: last own-currency token of the first matching line) and a fallback pass that requires `len(pattern.findall(line)) == 1` and the line to hold no match of the other fallback label, and takes the first own-currency token located after the label's match end.

**Tables (`pdf/extractor.py`)**: read all pages' text lines first; if none is header-like, then call `_tables(page)` for each page, else leave `tables=[]`. Header-likeness uses a public `is_header_line(text)` exported from `domain/statement_reader/layout.py` (rename of `_is_header`, same rule), so the adapter and the signature share one definition. `pdf` may import `domain`.

**Corrections (`services/imports.py`)**: in `correct_file`, after the existing `LookupError` checks, check applicability against `file.interpretation`. After `_read_document`, if the result is `unreadable` raise `EmptyRereadError` before assigning `pending.payload`, so nothing is saved (no commit). `clear_layout`: validate like `correct_file`, delete the `StatementLayout` row for `held.signature`, re-read with `LayoutOverride()` for both override and corrections (keep the keep-previous guard), save payload, commit once.

**Upsert (`db/repositories/layouts.py`)**: `sqlalchemy.dialects.sqlite.insert(StatementLayout).values(...).on_conflict_do_update(index_elements=[StatementLayout.signature], set_={col: func.coalesce(excluded.col, StatementLayout.col)})`. Add `delete_by_signature(session, signature) -> None`. No commit in the repository.

**Template**: fix the two whitespace slips, add the notice and the forget-layout form.

**Screens data (`tests/support/builders.py`)**: add `(2, 11, "STREAMBOX.COM", "$18.99", False)` to the December statement in `DESIGN_NEXT`. It is identical in date, amount and description to a line in the already imported November statement, so it is a duplicate on upload, and the rows to import stay at 10. Update `tests/integration/test_design_dataset.py` to also assert one duplicate. `tests/screens/test_screens.py` asserts, for `import-preview`, that `Duplicates skipped` is visible before the shot.

**Statement builders (`tests/support/statements.py`)**: add small helpers only if the integration tests need a real PDF: `zero_decimal(...)` (JPY-style lines) and a footer variant via the existing `summary=` argument. No new layout.

Files affected: `domain/statement_reader/{amounts,totals,layout,__init__}.py`, `domain/thresholds.py`, `domain/errors.py`, `pdf/extractor.py`, `db/repositories/layouts.py`, `services/imports.py`, `web/routes/imports.py`, `web/templates/imports/{_file_section,preview}.html`, plus the test files below.

## Slices

1. Reader defects, test first: unit tests in `test_reader_amounts.py` and `test_reader_period_totals.py` (or `test_reader_totals_check.py`, whichever holds `find_totals` tests), see them fail, fix `amounts.py` and `totals.py`.
2. Tables only without a text header: integration test in `test_pdfplumber_extractor.py` (spy on `pdfplumber.page.Page.extract_tables`), export `is_header_line`, change the extractor.
3. Layout repository: `ON CONFLICT` upsert and `delete_by_signature`, with the concurrent-upsert and delete integration tests.
4. Errors and `correct_file`: `CorrectionError` family, applicability and empty-re-read guards, unit tests in `test_imports_service.py`.
5. Route and template for the notice: `/import/correct` 400 path, `notice` callout, whitespace fixes; integration tests in `test_import_routes.py`.
6. Clear layout: `PreviewFile.layout_stored`, `clear_layout`, `/import/layout/clear`, button; unit and integration tests; add the route to the CSRF and unauthenticated lists in `test_import_routes.py`.
7. Screens: duplicates in the design dataset, dataset test, screens assertion. Run `factory/validate screens` and view `factory/screens/import-preview.png`.
8. `factory/validate all`; confirm no acceptance test file changed (`git diff --stat tests/acceptance` empty).

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | `tests/unit/test_reader_amounts.py`: parametrised JPY cases (store code after amount and balance, leading-zero code, plus the existing cases unchanged) via `find_money_tokens` and `read_statement` (`amount_count`/balance flag). |
| 2 | Unit tests on `find_totals`: two-label footer with two numbers gives `None`; one-label fallback line gives its first amount; `Total purchases` line unchanged. A `read_statement` case shows no mismatch warning from the footer. |
| 3 | `tests/integration/test_pdfplumber_extractor.py`: generated PDF with a text header, spy on `extract_tables` never called and signature still found; headerless PDF still calls it (so tables remain the fallback). |
| 4 | `test_imports_service.py` (unit, `FakePdfExtractor`, `FakeClock`): a Layout A file whose lines all carry a balance, `no_balance` raises `EmptyRereadError`, payload equals the value before. `test_import_routes.py`: same through HTTP, status 400, notice text in that file's section, preview still shows the old rows, expiry unchanged. |
| 5 | Unit and route tests: `swap_date` on a one-date file and `no_balance` on a no-balance file raise `CorrectionNotApplicableError` (400 plus notice, nothing changed); a repeated `no_balance` is refused; existing 404 cases untouched. |
| 6 | `tests/integration/test_import_routes.py` (or a new `test_statement_layouts.py`) with two sessions from the app's session factory: both upsert one signature, one row, merged fields; a `None` field keeps the stored value. |
| 7 | Route tests: button present only with a stored layout; POST clears the row, re-reads the file with the unstored reading, 303 to `#file-N`, missing CSRF 403, unauthenticated redirect, bad index 404, expired preview 404 page. |
| 8 | `tests/unit/test_html_helpers.py` or a route test asserting the rendered HTML contains `id="file-0" data-testid="file-section"` (spacing) and the page renders. |
| 9 | `test_design_dataset.py` asserts one duplicate; `tests/screens/test_screens.py` asserts `Duplicates skipped` visible; manual look at `factory/screens/import-preview.png`. |
| 10 | `factory/validate all`; M1 acceptance tests AT-020 to AT-031 run unedited (`tests/acceptance/test_f02_import.py` and related). |

## Risks

- The amount-then-four-digit-code ambiguity for JPY cannot be solved by position alone; documented limit, covered by the existing "no balance column" correction.
- Skipping `extract_tables` whenever any page has a header-like text line differs slightly from the signature rule (header before the first dated line). A statement whose only header-like line comes after dated lines would now get no signature. Judged rare; the text-header case is the common one and the speed gain is the task's point.
- Adding a duplicate line to the December design statement could shift counts used by other screens or tests; Build searches for users of `seed_design_dataset` (only `test_design_dataset.py` and `test_screens.py` today) and runs the screens suite.
- `ON CONFLICT` uses the SQLite dialect insert; ADR-004 fixes SQLite as the only database, so this is within the stack.
- Existing integration tests that post `/import/correct` with an inapplicable correction and expect 303 would now get 400; Build checks `test_import_routes.py` (around the headerless `swap_date` case) and, if a test relies on it, reports it rather than editing an acceptance test (these are integration tests, so they may be adjusted when the PRD-consistent behaviour changes, noting why).

## Decisions

- The two JPY rules are: cap the trailing whole-number run at the first two tokens, and never treat a leading-zero whole number as an amount — the task says to cap the run but not at what; two is amount plus balance, and leading zeros are how store codes are printed.
- The totals fallback requires exactly one fallback label on the line and uses the first amount after it — a footer with two numbers is the defect to remove; `Total ...` patterns are left as they are to keep T007's behaviour.
- Tables are skipped when any page's text lines contain a header-like line, using one shared `is_header_line` — the extractor does not know the date format, so it cannot reproduce the "before first dated line" rule exactly.
- A refused or empty-re-read correction answers 400 and re-renders the preview with a callout in that file's section, not a redirect — it matches the form-error convention and needs no flash storage.
- Messages: `That correction doesn't apply to this statement` and `That change would leave no transactions, so the previous reading was kept` — the PRD gives no wording for these, so the text is plain and short.
- "Clear a stored layout" deletes the stored row immediately and re-reads the file without it, rather than waiting for Confirm — the user sees the effect straight away and there is nothing to undo later; confirm no longer re-saves the dropped corrections.
- The duplicates scenario reuses an existing November line in the December design statement, so rows to import stay at 10 and only the duplicate count changes.
- No schema change and no Alembic revision — `signature` is already unique.
