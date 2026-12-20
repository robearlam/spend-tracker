# Task Plan — T005: Import: upload, preview and confirm

Task: T005
Run: RUN-2026-12-20-T005-PLAN
Date: 2026-12-20

## Goal

The user uploads one or more statement PDFs on `/import`, sees a per-file preview of what the reader found (transactions, lines it could not read, how it interpreted the statement), and confirms to save them as one import. Nothing is saved before the confirm, and PDF bytes are dropped right after parsing. Saved rows go in the new `transaction` table with original and effective columns, a normalised merchant name and category Other.

## Acceptance Criteria

Refined from the task file; scope unchanged.

PRD acceptance tests turned on (delete the `@pytest.mark.skip` line only, in `tests/acceptance/test_f02_import.py`):
- AT-020 `test_f02_layout_b_example`
- AT-021 `test_f02_layout_c_example`
- AT-022 `test_f02_foreign_currency_amount_is_ignored`
- AT-023 `test_f02_numeric_dates_are_read_month_first_for_us_users`
- AT-024 `test_f02_numeric_dates_are_read_day_first_for_other_users`

Other tests in that module (layout A, AT-025 to AT-029) stay skipped: they need the dashboard, the transactions list, the column override or the totals warning (T006, T007, T010). The `PENDING_READER` constant stays because they still use it.

Criteria:
1. `Site.upload(*paths)` and `Site.confirm(preview)` work (contracts in `tests/support/site.py` unchanged) and the five tests above pass unmodified.
2. `/import` shows the drop zone and file picker (works with no JavaScript), the selected files with sizes, and "N files selected". With JS, submitting disables the button and shows a spinner and `Reading N statements…`.
3. Upload validation (whole upload refused, status 400, message on the upload page, nothing stored):
   - a file without a `%PDF-` header, whatever its name: `<name> isn't a PDF`;
   - more than 24 files: `You can upload up to 24 files at a time`;
   - a file over 10 MB (10 * 1024 * 1024 bytes), counted while the bytes are read: `<name> is larger than 10 MB`;
   - an upload with no file chosen: `Choose at least one PDF`.
4. A file pdfplumber cannot open, an image-only PDF, or a PDF with no transaction lines is "unreadable". If every file is unreadable, `/import` is re-rendered with the error alert (`Couldn't read any transactions from this PDF`, file name, `Nothing was saved.`, the two bullet hints from the mockup) and no `pending_import` row is written. If at least one file is readable, the user is redirected (303) to `/import/preview/{id}`; each unreadable file shows the same message inside its own section and the other files can still be imported.
5. The preview page shows:
   - stat cards: to import, lines couldn't be read, purchases to import (net of nothing: purchases only);
   - per file: name, statement period (account date format) when found, count pills, the interpretation panel (date column used, balance column found or not, credit notation(s) seen), the To import table (date, description as printed in mono, merchant name, type tag, amount, `CR` marker on credits, category Other), the "Couldn't read" block with page number and raw line;
   - a sticky bar with Cancel and `Import N transactions` (`Import 1 transaction` for one). With 0 to import the primary button is disabled and reads `Nothing to import`.
6. Confirm (`POST /import/confirm`) writes all readable files' rows in one `import_batch` and one commit, then redirects (303) to `/import/done/{batch_id}`, which shows `Imported N transactions`, the file names, the spend added in total and per month (purchases minus refunds, grouped by calendar month of the transaction date), repayments (not counted), `Go to dashboard` and `Import more statements`. The pending row is deleted.
7. Stored rows: `original_*` equal the effective columns at import; `amount_minor` is integer hundredths and positive; `type` is `purchase`, `refund` or `repayment`; `merchant` comes from `domain/merchant.normalise_merchant`; `category_id` is the `is_other` category; `categorised_by` is `none`; `edited`, `reviewed` false.
8. A confirm for an unknown or expired preview (older than 1 hour by the injected `Clock`) saves nothing and re-renders `/import` (status 400) with `This preview has expired. Upload your statements again.`. Cancel deletes the pending row and redirects to `/import`; nothing saved. Expired rows are purged on every upload. A second confirm of the same preview (double click) saves nothing more.
9. Amounts show through the `money` filter in the account's currency and dates through the `date` filter in the account's date format; every date is `<time datetime="YYYY-MM-DD">`.
10. Every import route redirects to `/login` when logged out; every POST returns 403 without a CSRF token.
11. Logs for the import path contain no descriptions, amounts, merchant names, file names or file contents (only counts and ids).
12. The four import screens match their mockups at desktop width (no phone mockups exist for them; at 390 px the pages must have no horizontal scroll) apart from the omissions listed under Design. `tests/screens/test_screens.py` moves `import-upload`, `import-preview`, `import-error`, `import-done` to `DELIVERED`, seeded through `Builders.seed_design_dataset()`.
13. `factory/validate all` passes.

## Design

### UI

Mockups: `factory/design/screens/import-upload.png`, `import-preview.png`, `import-error.png`, `import-done.png` (HTML next to each). All inside the shared frame (`templates/frame.html`), content column `max-w-240` (960 px). Colours only from tokens; no inline script or `style=`.

Templates (new, under `src/spend_tracker/web/templates/imports/`):
- `index.html`: upload page. Optional error alert at the top (the import-error state, with `role="alert"`), then a card holding the form (`method="post" action="/import" enctype="multipart/form-data"`, hidden `csrf_token`). The drop zone is a `<label>` wrapping `<input type="file" name="files" multiple accept="application/pdf,.pdf" class="sr-only">`, dashed border, upload icon in a soft circle, "Drop statement PDFs here, or **choose files**", the hint line from the mockup. Below it the selected-file list (JS fills it; rows are PDF badge, name, size, remove X), "N files selected" and the primary `Read statements` button (disabled until a file is chosen when JS is on). The "Recent imports" card (Imported, Statements, Period, Transactions) shows only when at least one `import_batch` exists.
- `preview.html`: header "Check before importing" + lead "Nothing has been saved yet. Check the numbers match your statements, then import."; 3 stat cards (to import in accent colour, lines couldn't be read in warning colour when above 0, purchases to import); one `<section>` per file; a form wrapping the sticky bar with hidden `csrf_token` and `preview_id`, Cancel (`<button formaction="/import/cancel">`, secondary) and the primary Import button. A file with 0 to import and no unreadable section is collapsed (`<details>` closed); others open.
- `_file_section.html`: file head (PDF badge, name, period, pills `N to import` ok, `N unreadable` warning), the interpretation panel, the To import table, the unreadable block. An unreadable file shows an error-soft block: `Couldn't read any transactions from this PDF` with the two hints, and no table.
- `done.html`: success card (tick in a soft green circle, `Imported N transactions`, `From a.pdf, b.pdf`), a stat card with the added-spend total, a per-month list (`November 2026 ... $486.30`), `Repayments (not counted)`, `Go to dashboard` (secondary button), and `Import more statements` link. Review-flag card omitted (M2).
- Macros in `templates/macros/`: `file_badge` (PDF badge), `tx_type_tag` (Purchase grey, Refund green, Repayment grey) and, if missing in `macros/alert.html`, an error alert variant. Icons needed in `macros/icons.html` if absent: `upload-doc` (exists), `check`, `x`, `alert-circle`, `chevron-down`.

Row markup contract (read by `Site`; `data-testid` attributes are the API):
```
<tr data-testid="tx-row">
  <td><time datetime="2026-11-01">01/11/2026</time></td>
  <td><span data-testid="description" class="font-mono">EXAMPLE CAFE HILLTON</span>
      <span data-testid="merchant" class="text-xs text-ui-muted">EXAMPLE CAFE HILLTON</span></td>
  <td><span data-testid="kind">Purchase</span></td>
  <td><span data-testid="category">Other</span></td>
  <td class="text-right tabular-nums"><span data-testid="amount">$5.50</span> <span>CR</span></td>
</tr>
```
Other testids: `date-column` (one per file: the sentence about which date was used), `unreadable-line` (raw line text), `warning` (none rendered in T005; T007 adds them), `file-name`, `file-section`. The page contains the text `Couldn't read any transactions from this PDF` for an unreadable file.

Interpretation panel wording (assumed): date column `Used the earlier date on each line (the transaction date)` when two dates were seen (`later` for the later date), else `Each line has one date`; balance `A balance column was found and ignored` / `No balance column found`; credits `Credits marked with: CR, a leading minus ...` / `No credits found`. No override buttons (T007).

Responsive: under 768 px each table row becomes a stacked block (date and amount on one line, description beneath); sticky bar stacks with 44 px touch targets; drop zone full width. 768 to 1023 px follows the frame.

Mockup parts left out (decisions recorded): the duplicates stat and section (T008), column-override buttons and totals warning (T007), the review-flag card and "categorised automatically" row (M2/T009), unreadable count on the done page, the Flagged column in Recent imports.

JS (`web/static/js/app.js`, additive, no inline code): on `[data-upload-form]`: file `change` renders the list and count, remove button rebuilds `input.files` through `DataTransfer`, dragover/drop on the zone sets `input.files`, non-PDF names ignored client-side (server still checks content); `submit` disables the button, shows a spinner and `Reading N statements…`, and marks the zone disabled.

### HTTP routes

All in `web/routes/imports.py` (`APIRouter`), registered in `app.py`; all behind the login gate (none in `PUBLIC_PATHS`), all POSTs behind the existing CSRF middleware.

| Route | Behaviour |
|---|---|
| `GET /import` | upload page; recent imports |
| `POST /import` (multipart `files`) | validate, read, preview. 303 to `/import/preview/{id}`; or 200 re-render of `/import` with the error alert when nothing is readable; 400 re-render for validation errors |
| `GET /import/preview/{id}` | preview page; unknown or expired id: `/import` re-rendered with the expiry message, status 404 |
| `POST /import/confirm` (`preview_id`) | saves; 303 to `/import/done/{batch_id}`; expired: 400 re-render of `/import` with the message |
| `POST /import/cancel` (`preview_id`) | deletes pending; 303 to `/import` |
| `GET /import/done/{batch_id}` | summary; unknown id 404 |

Errors: new subclasses of `SpendTrackerError` in `domain/errors.py`: `TooManyFilesError`, `FileTooLargeError(name)`, `NotAPdfError(name)`, `NoFilesError`, `PreviewExpiredError`, `NothingToImportError`; the existing `UnreadablePdfError` keeps the PRD wording. Routes catch `SpendTrackerError` and re-render.

### Data model

New Alembic revision `0004_create_import_tables.py` (down_revision `0003`), one revision for the task. Models in `db/models.py`:

- `ImportBatch` (`import_batch`): `id` PK; `created_at` UtcDateTime; `file_names` JSON (list of str); `period_start`, `period_end` Date nullable; `imported_count` int; `duplicate_count` int default 0 (written 0 until T008).
- `Transaction` (`transaction`): `id` PK; original columns `original_date` Date, `original_amount_minor` int, `original_description` str(512), `original_type` str(16); effective columns `date` Date, `amount_minor` int, `type` str(16), `merchant` str(255), `category_id` FK `category.id` ondelete RESTRICT, `note` Text nullable, `edited` bool default false, `categorised_by` str(16) default `none`, `reviewed` bool default false; `import_batch_id` FK `import_batch.id` ondelete CASCADE. Indexes exactly as ADR-004: `(date)`, `(merchant)`, `(category_id, date)`, `(original_date, original_amount_minor, original_description)`.
- `PendingImport` (`pending_import`): `id` str(32) PK, `created_at`, `expires_at` UtcDateTime (index on `expires_at`), `payload` JSON.

Payload shape (plain dataclasses in `services/imports.py`, serialised with `json`): `{"files": [{"name", "unreadable": bool, "period": [iso, iso] | null, "interpretation": {date_column, two_dates_seen, balance_column_found, credit_notations[]}, "transactions": [{"date", "description", "amount_minor", "type", "merchant"}], "unreadable_lines": [{"page", "text"}]}]}`. Only parsed rows are stored; PDF bytes never reach the database or disk. Foreign-key pragma is already on.

### Domain additions

- `domain/merchant.py`: `normalise_merchant(description: str) -> str` (heuristics in the decision log; constants for processor prefixes and state/country codes live at the top of the module, tunables referenced from `domain/thresholds.py` only if numeric).
- `domain/thresholds.py` gains `MAX_UPLOAD_FILES = 24`, `MAX_UPLOAD_FILE_BYTES = 10 * 1024 * 1024`, `PENDING_IMPORT_MINUTES = 60`, `MAX_UPLOAD_BODY_BYTES`, each with the PRD/ADR name in a comment (the per-file and count limits are "(assumed)" in PRD NFR).

## Approach

Layering follows ADR-002: `web` parses the multipart request and renders, `services/imports.py` does the use cases, `db` holds models and one small repository, the existing `PdfExtractor` port and `read_statement` do the reading. `web` may not import `db` or `sqlalchemy`.

`services/imports.py` (functions take `Session` first; reads never commit; each write commits once):
- `StatementUpload(name: str, content: bytes)` frozen dataclass.
- `preview_import(session, clock, extractor, uploads: Iterable[StatementUpload]) -> PreviewResult`: purge expired `pending_import` rows; look up the account's `currency` and `date_format`; for each upload (consumed lazily, one at a time) check the `%PDF-` header (else `NotAPdfError`), call `extractor.extract`, catching `UnreadablePdfError` as "unreadable file", run `read_statement(document, ReaderOptions(...))`, treat zero transactions as unreadable, compute merchants, then drop the bytes. If at least one file is readable, store one `pending_import` row (expires `clock.now() + 60 min`) and commit once; otherwise commit only the purge and return a result with `preview_id=None` and the unreadable file list. Returns a `PreviewView` dataclass (files, totals) for rendering. Nothing raised mid-stream is committed.
- `get_preview(session, clock, preview_id) -> PreviewView` (raises `PreviewExpiredError`; expired rows are deleted on read).
- `confirm_import(session, clock, preview_id) -> int`: load, check expiry, create one `ImportBatch`, bulk-add `Transaction` rows with category Other, delete the pending row, commit once. Zero rows raises `NothingToImportError`. A missing row (already confirmed) raises `PreviewExpiredError`.
- `cancel_import(session, preview_id) -> None`.
- `get_import_summary(session, batch_id) -> ImportSummary` (counts, file names, month totals, repayments total) and `recent_imports(session, limit=5)`. Month totals use SQL aggregates through `db/repositories/transactions.py` (`spend_by_month_for_batch`, `repayments_for_batch`; sum of `CASE` on type over integer columns, `GROUP BY strftime('%Y-%m', date)`). Services return dataclasses, never ORM objects.

Web helpers:
- `web/uploads.py`: reads each `UploadFile` in 64 KB chunks and raises `FileTooLargeError` once the running size passes 10 MB; enforces the 24-file count before any read; yields `StatementUpload` lazily as a generator so the service holds one file at a time. Routes call the sync service from a sync `def` route; `UploadFile.file` is read through its sync `.file` handle.
- `web/formatting.py` (new): Jinja filters `money(amount_minor, currency_code)` (via `domain.money.format_money` and `get_currency`), `date(d, date_format)` (via `domain.dates.format_date`), `month_label(year_month)`. Registered on `templating.templates.env`; templates take `currency` and `date_format` from the page context supplied by one small helper that asks `services.imports` for the account display settings.
- `web/middleware.py`: `_read_body` gets a size cap for multipart bodies (24 x 10 MB + 1 MB); beyond it the middleware answers 413 with a short page. Needed because that middleware buffers the form body before the route runs.

Composition: `app.py` includes the new router; `create_app` already wires `pdf_extractor` and `clock` into `app.state`; routes pull them from `request.app.state`.

Logging (`logger = logging.getLogger(__name__)`): `Import preview created: %d files, %d readable, %d transactions`, `Import confirmed: batch %d, %d transactions`, `Import cancelled`, `Purged %d expired previews`. Never a name, description, amount or merchant. The extractor's existing log line logs only the exception type.

Assumptions worth flagging: the new error wordings are not in the PRD (decision logged); the whole upload is refused when any file fails validation, rather than partially accepted.

## Slices

1. **Domain.** `domain/merchant.py` with unit tests (PRD examples first), new thresholds, new error classes. Pure, no other dependencies.
2. **Schema.** Models `ImportBatch`, `Transaction`, `PendingImport`; revision `0004`; the existing migration comparison test must pass.
3. **Repository and service.** `db/repositories/transactions.py`, `services/imports.py` (`preview_import`, `get_preview`, `confirm_import`, `cancel_import`, `get_import_summary`, `recent_imports`) with unit tests against `db_session` and `FakePdfExtractor`/`FakeClock`.
4. **Formatting and upload helpers.** `web/formatting.py` filters with unit tests, `web/uploads.py`, the multipart body cap in `middleware.py`.
5. **Routes and templates.** `web/routes/imports.py`, registered in `app.py`; templates, macros, icons; Tailwind classes per mockups; run `factory/validate build`. Compare against the mockups visually.
6. **JS.** Selected-file list, remove, drag and drop, reading state in `static/js/app.js`.
7. **Driver.** `Site.upload` and `Site.confirm` in `tests/support/site.py` plus HTML-reading helpers (a small parser for `data-testid` elements, `<time datetime>` and hidden inputs) in `tests/support/html.py` with unit tests in `test_html_helpers.py`. Delete the five skip decorators. Run the five acceptance tests.
8. **Integration tests.** Route tests, limits, CSRF, expiry, cancel, PDFs-not-kept, log hygiene, plus the browser tests.
9. **Screens.** Split the `live_server` fixture to expose `live_app`; add a login-only browser helper; `Builders.seed_design_dataset()`; update `tests/screens/test_screens.py` (the four names to `DELIVERED`, each driven through the UI) and check the output PNGs against the mockups.
10. **Gate.** `factory/validate all`; fix lint, mypy strict, import-linter and bandit findings.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | The five acceptance tests; they drive the real pdfplumber adapter on generated PDFs through `Site` |
| 2 | Browser test (`@pytest.mark.browser`): `set_input_files` of two generated PDFs shows `2 files selected`, remove X drops one, button enabled; the reading state is checked by attaching a `submit` listener with `preventDefault` after app.js's, then clicking `Read statements` and asserting the button is disabled and shows `Reading 2 statements…` |
| 3 | Integration (`tests/integration/test_import_routes.py`): non-PDF bytes named `.pdf` refused (400, message, no pending row); 25 small files refused; an 11 MB `%PDF-` body refused (fake extractor so no big PDF is needed); a file just under 10 MB accepted; no file chosen refused |
| 4 | Integration with `FakePdfExtractor.fail_with = UnreadablePdfError()`: single file gives the error alert and no pending row; two files (one unreadable via `pages_by_name`) gives a preview with the message inside that file's section and an enabled Import button. Real adapter: `statements.image_only` and `statements.no_transactions` |
| 5 | Integration: preview page text, stat cards, pills, interpretation sentences, row testids, `Nothing to import` disabled state through the template with an empty to-import list (service unit test builds the view) |
| 6, 7 | Unit (service, `db_session`): confirm stores integer minor units, original equals effective, Other category, merchant normalised, one batch for many files, period min/max, one commit (pending gone); integration: redirect to done page, text, per-month totals with a statement spanning two months, repayments excluded from the spend |
| 8 | Unit and integration: confirm of unknown id, of an expired id (advance `FakeClock` 61 minutes), and a repeat confirm save nothing; cancel saves nothing; purge on upload (an expired row disappears); `DELETE`-free check that no `.pdf` file exists under the data dir and the payload holds no bytes |
| 9 | Unit tests for the three filters (JPY zero decimals, minus sign, all three date formats); integration: a `MM/DD/YYYY` account sees `03/04/2026` style dates with ISO `datetime` attributes |
| 10 | Integration: GET and POST of all six routes redirect to `/login` when logged out; each POST without `csrf_token` returns 403 (including a multipart upload) |
| 11 | Integration with `caplog` at DEBUG: upload, preview, confirm of a generated statement; assert no description, merchant, amount, file name or `%PDF` text in any record |
| 12 | `factory/validate screens` renders the four PNGs; compared by eye with the mockups; browser test at 390 px asserts `document.documentElement.scrollWidth <= innerWidth` on the upload and preview pages |
| 13 | `factory/validate all` |

Also: `domain/merchant` table-driven tests (PRD's three examples, each listed prefix, store number, trailing state code, no-prefix description unchanged, empty and punctuation-only input); `body cap` test (a multipart body over the cap gets 413); migration test (the revision applies to an empty database and `compare_metadata` is clean; indexes exist).

## Risks

- **Merchant heuristics** guess a trailing suburb without a place-name list; some names may lose a word (`SQ *BLUE BIRD CAFE` becomes `BLUE BIRD`). Consistent across months, so rules and recurring detection still work; T009 and T012 let the user correct names. Kept easy to tune (constants in one module).
- **Memory with 24 large files.** Starlette spools uploads to temp files, the CSRF middleware buffers the whole body once, and the body cap bounds it. Parsing is one file at a time. If the cap causes trouble the fix is a header-based token for uploads, not removing the cap.
- **Double multipart parse.** The CSRF middleware parses the form to read the token and replays the body to the route. Existing behaviour; the upload tests exercise it for the first time.
- **Seeding the live server** (`live_app` split) touches shared fixtures in `tests/support/browser.py`; existing screens tests (`login`, `create-account`, `dashboard-empty`) must keep working with the unchanged `live_server` URL fixture.
- **Acceptance tests are frozen.** If one fails against the PRD, report it; do not edit assertions. Likely trouble spots: the order of rows and the `amount` text (hence the decisions above).
- **Browser sandbox.** Browser and screens tests follow the `FACTORY_SANDBOX` convention; keep each to a single context.
- **`transaction` is an SQL keyword.** SQLAlchemy quotes it; raw SQL in repositories must go through `select()`, not text.
- **Tailwind compile.** New utility classes only appear after `factory/validate build`; the compiled CSS is a build output.

## Decisions

Also logged with `factory-state decision add` (stage Plan).

- Preview handle is a random url-safe string used as the `pending_import` primary key and in the URL; unguessable.
- All files unreadable: re-render `/import` with the error alert and store nothing (matches `import-error.png`); some readable: preview with the unreadable file in its own section.
- Non-PDF content, too many files or an oversized file refuses the whole upload (400); size enforced while streaming in the web layer, service consumes uploads lazily; message wording assumed.
- Merchant normalisation uses conservative heuristics, documented in the log, covering the three PRD examples without a place-name list.
- Mockup elements owned by later tasks are omitted (duplicates, column override, totals warning, review-flag card, Flagged column, unreadable count on done page); Recent imports card kept from `import_batch`.
- Preview keeps statement order, shows 8 rows then a no-JS `<details>` for the rest; `amount` testid contains only the amount, `CR` is a sibling.
- CSRF middleware gets a request-body cap (24 x 10 MB + 1 MB, 413) so the per-file limit bounds memory.
- Screens are seeded through a `live_app` fixture and a `Site` over the same app, with a login-only browser helper.
- Button text is `Import 1 transaction` for a single row, `Nothing to import` (disabled) for none (assumed from design.md).
