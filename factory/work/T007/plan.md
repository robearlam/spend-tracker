# Task Plan — T007: Column check, statement layouts and totals check

Task: T007
Run: RUN-2026-12-20-T007-PLAN
Date: 2026-12-20

## Goal

The import preview lets the user fix how a statement was read (use the other date column, or say there is no balance column). The preview re-reads the held lines without a second upload, and the correction is stored on confirm so the next statement with the same column headers is read that way automatically. The preview also warns, without blocking the import, when the extracted purchases or credits differ from the totals printed on the statement.

## Acceptance Criteria

Turns on: AT-025 (`test_f02_date_column_correction_is_remembered_for_the_layout`) and AT-026 (`test_f02_totals_mismatch_warns_but_can_still_be_imported`) in `tests/acceptance/test_f02_import.py`. Build deletes only their `@pytest.mark.skip` decorators. `PENDING_CORRECTION` and `PENDING_TOTALS` constants become unused and are removed. `PENDING_READER` stays.

1. Each readable file's "How this statement was read" block shows the date column used, the balance column finding and the credit notation (already built). It now also offers two correction buttons, each its own POST form with CSRF:
   - "Use the other date column", shown only when `two_dates_seen`. It toggles earlier and later, and the `data-testid="date-column"` text updates to "Used the later date on each line".
   - "There is no balance column", shown only when a balance column was found. After use, the block reads "No balance column found".
2. A correction re-reads the file from its held extracted lines. The PDF is not needed again, and the pending import's expiry is unchanged. Only the corrected file changes. Other files in the same upload are untouched, even with different headers.
3. On confirm, each file the user corrected, and that has a header signature, saves or updates a `statement_layout` row keyed by the normalised header text. A file with no header row (`layout_signature is None`) stores nothing. Files the user did not correct store nothing.
4. On upload, a file whose signature matches a stored layout is read with that layout's override. It wins over the "earlier of two dates" default (intake ambiguity 3). Header matching is case- and whitespace-insensitive because the reader already normalises the signature. With no signature nothing is matched.
5. Totals check: when the reader finds a purchases total, the file's extracted purchases (sum of `purchase` rows) are compared with it. When it finds a credits total, the sum of `refund` and `repayment` rows is compared with it. A difference shows an amber warning in that file's section, with `data-testid="warning"`:
   - `Extracted purchases $1,180.20 don't match the statement's $1,195.20: some lines may have been missed`
   - `Extracted credits ... don't match the statement's ...: some lines may have been missed`
   - There is no warning when the amounts are equal or the statement prints no recognisable total.
   - Amounts use the `money` filter and the account's currency. Confirm stays enabled.
   - Totals are recomputed after a correction.
6. The panel and warning match `import-preview.png` in layout and components at desktop and phone width. The mockup has no panel, so the panel keeps the current `_file_section.html` look and the warning uses the amber callout style.
7. `POST /import/correct` requires login (redirect to `/login`) and CSRF (403 without a token). An expired or unknown preview shows the upload page with the expired message. A file index that is out of range, or that points at an unreadable file, gives 404.
8. Tests listed in the Test Plan pass and `factory/validate all` passes.

## Design

### UI (`templates/imports/_file_section.html`, `preview.html`)

- The "How this statement was read" block keeps its list. Under the list is a row of small secondary buttons (`btn btn-sm`, outline), wrapped on phones, with at least 44 px height under `md`. Each button is a `<form method="post" action="/import/correct">` with hidden `csrf_token`, `preview_id`, `file_index` (loop index) and `correction` (`swap_date` or `no_balance`). They work as plain forms, so no HTMX is needed.
- The warning callout sits inside the file's `<details>`, above "To import". It uses `bg-ui-warning-soft`, `text-ui-warning` and the `alert-circle` icon, which the "Couldn't read" block already uses. The text is in a `<p data-testid="warning">`.
- The `preview.html` page-level stat cards are unchanged. The `date-column` testid stays on the `<li>`.
- After a correction the route redirects to `/import/preview/{id}#file-{index}`. Give each `<details>` the id `file-{index}`.

### HTTP

| Route | Notes |
|---|---|
| `POST /import/correct` | Form: `preview_id`, `file_index` (int), `correction` in `swap_date`, `no_balance`. Success is 303 to `/import/preview/{id}#file-{n}`. Expired preview: `_render_upload` with the message, status 404 (as `preview_page` does). Bad index or correction value: `HTTPException(404)` or 400. CSRF is covered by the existing middleware. |

### Data model

New table `statement_layout`, added in Alembic revision `0005_create_statement_layout.py` (hand-reviewed autogenerate):

- `id` integer primary key.
- `signature` String(512), not null, unique.
- `date_choice` String(8), nullable (`earlier` or `later`).
- `has_balance_column` Boolean, nullable.
- `created_at` and `updated_at` are not needed.

Matching `StatementLayout` model in `db/models.py`. `test_migrations` is extended for the table and its unique index. NULL means "no override for that field".

### Pending payload (JSON, per file)

New keys, all optional when decoding, because tests build payloads by hand:

- `lines`: `[{"number": n, "lines": [..]}]`, the extracted text lines. Tables are not kept. The signature is computed up front.
- `signature`: str or null.
- `totals`: `{"purchases_minor": int|null, "credits_minor": int|null}`.
- `override`: `{"date_choice": str|null, "has_balance_column": bool|null}`, the effective override used for the last read. It is the stored layout merged with user corrections.
- `corrections`: the same shape, holding only fields the user changed, which are persisted on confirm.

A file without `lines` cannot be corrected, so the correction is refused with 404.

## Approach

Everything is wired through `services/imports.py`, plus small pure additions in `domain/` and one repository module. The reader (T004) already provides the override, interpretation, signature and totals.

- **Domain** (`domain/statement_reader/`):
  - Export `layout_signature` from `__init__.py`.
  - In `totals.py`, add `TotalsMismatch` (frozen dataclass: `kind` of `purchases` or `credits`, `extracted_minor`, `statement_minor`) and `check_totals(totals, purchases_minor, credits_minor) -> list[TotalsMismatch]`. It is pure and returns only entries where the statement total exists and differs.
- **Repository** `db/repositories/layouts.py`:
  - `find_by_signature(session, signature) -> StatementLayout | None`.
  - `upsert(session, signature, date_choice, has_balance_column)`, which updates only non-None fields. It does not commit; the service commits once.
- **Service** `services/imports.py`:
  - `PreviewFile` gains `warnings: list[TotalsWarning]` (kind, extracted and statement amounts) and `corrections`. It also gains private fields for `lines`, `signature` and `override`. Hold these in a separate frozen `HeldReading` dataclass on `PreviewFile` (`held: HeldReading | None = None`) so the public view stays small.
  - `_read_one`: after `extractor.extract`, compute `layout_signature(document, date_format)` and look up a stored layout. If one matches, build `LayoutOverride` and pass it in `ReaderOptions`. Run `read_statement`, build the `PreviewFile`, and keep the lines, signature, totals and override. `preview_import` passes the session into `_read_one`.
  - `correct_file(session, clock, preview_id, file_index, correction)`:
    - Load the live pending import and decode.
    - Raise `LookupError` for a bad index, an unreadable file or missing lines.
    - Update the override (`swap_date` toggles earlier and later; `no_balance` sets `has_balance_column=False`).
    - Record the same field in `corrections`.
    - Rebuild an `ExtractedDocument` from the held lines and call `read_statement` with the new override.
    - Replace that one file, re-encode and commit.
    - If the re-read yields no transactions, the file is shown as unreadable, as today. This is possible after "no balance" on a statement with balances.
    - Log counts only (`"Import preview corrected: %s"` with the correction name, no names or amounts).
  - `_warnings(result_totals, rows)`: calls `check_totals`. Credits are compared against the sum of rows with type `refund` or `repayment`.
  - `confirm_import`: before the commit, for each readable file with `corrections` and a signature, call `layouts.upsert(...)`. This stays in the one commit, so confirm remains all or nothing. Cancel or expiry stores nothing.
  - `_encode` and `_decode` carry the new keys. `_decode` uses `.get` with defaults.
- **Web**: add the `/import/correct` route to `web/routes/imports.py`, catching `SpendTrackerError` for expiry and mapping `LookupError` to 404. Update the templates. No JS and no inline styles (CSP).
- **Driver** `tests/support/site.py`: implement `Site.swap_date_column(preview)`. It GETs `/import/preview/{token}`, reads `csrf_token` and the form's `file_index`, and POSTs `correction=swap_date` to `/import/correct` for file 0 with redirects followed. It returns `read_preview(response.text)`. This keeps the existing signature and contract (it returns a `Preview`). `read_preview` already fills `date_column` and `warnings` from the testids, so no change is needed there. It does not edit any assertion.
- The driver should select the swap form by its `correction` value. If `tests/support/html.py` lacks a helper for this, add a small one (for example `forms_with_field(html, "correction", "swap_date")`) with its own unit test in `tests/unit/test_html_helpers.py`.

Layers: the domain stays pure, services use the repository, and web has no db imports. `lint-imports` should pass unchanged.

## Slices

1. **Domain.** Export `layout_signature`. Add `TotalsMismatch` and `check_totals` in `totals.py`, with unit tests (including all three layouts).
2. **Data.** Add the `StatementLayout` model, Alembic revision 0005, the `layouts` repository and migration tests.
3. **Held reading and totals warnings.** Extend the payload encode and decode, `PreviewFile` and `_read_one`. Compute warnings. Unit-test the service (round trip, old payload shapes, warnings for purchases and credits, no warning when equal or absent).
4. **Stored layouts.** Look up the signature in `_read_one` and apply the override. Persist corrected layouts in `confirm_import`. Unit tests: applied on the next upload, merge-only update, no signature means nothing stored or matched, uncorrected files store nothing, cancel stores nothing.
5. **Correction.** Add the `correct_file` service and the `POST /import/correct` route. Add the correction forms and warning callout in `_file_section.html`. Integration tests.
6. **Driver and acceptance.** Implement `Site.swap_date_column`. Delete the two skip decorators and the unused constants. Run both acceptance tests.
7. **Screens and gates.** Check the `import-preview` screen test and the phone layout. Run `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| 1, 2 | Integration (`tests/integration/test_import_routes.py`, fake extractor): the swap button appears only with two dates; posting it changes the shown date column and the row dates; "no balance" button visibility and effect; preview expiry is unchanged. A two-file upload with different headers is corrected on file 0 and file 1 is unchanged. Unit (`test_imports_service.py`): `correct_file` rebuilds from held lines and never calls the extractor again (`fake_pdf.calls` is unchanged). |
| 3 | Unit and integration: confirm after a swap creates one `statement_layout` row (signature, `later`, balance NULL). A second correction on the same signature updates it without wiping other fields. An uncorrected confirm stores nothing. A file with no header row stores nothing. |
| 4 | Integration: a stored layout is applied on the next upload (`later` date used with no click). Different or differently cased and spaced header text still matches via the normalised signature, and a different header does not match. A signature of `None` matches nothing. Plus AT-025. |
| 5 | Unit: `check_totals` cases (equal, differs, one total only, none). Service and integration: the purchases warning text is exactly `Extracted purchases $1,180.20 don't match the statement's $1,195.20: some lines may have been missed`. A credits warning (a "Total credits" summary line), no warning when matching, confirm still works. Reader totals detection on layouts A, B and C summary lines (unit, `tests/unit/test_reader_period_totals.py` or a new module). Plus AT-026. |
| 6 | `factory/validate screens` renders `import-preview`. Compare the new block by eye at 1440 and 390 px. If the seeded screen has no mismatch, add a warning-state case to the screens test only if it is cheap. |
| 7 | Integration: `/import/correct` logged out redirects to `/login` (extend the existing parametrised POST list). Without a CSRF token it returns 403 (extend that list). Unknown or expired preview returns the expired message. A bad index or correction value gives 404 and an unreadable file index gives 404. |
| 8 | `factory/validate all`. Migration test: `upgrade head` matches the models. |

Also keep the existing log-hygiene tests green: the correction path logs no names, descriptions or amounts.

## Risks

- **Payload size and privacy.** Holding the extracted lines doubles pending-row content. It is the same data class as the rows, is purged after 60 minutes, and is never logged. Twelve statements stay well below SQLite limits.
- **Hand-built payloads in existing tests.** They omit the new keys, so `_decode` must default them, and `test_the_stored_preview_holds_parsed_rows...`-style tests may need an updated expected key set. Changing these non-acceptance tests is allowed.
- **"No balance" on a statement that has balances** turns every two-amount line into an unreadable line (the reader's rule). The user sees this immediately in the preview and can cancel. No extra handling.
- **Signature coverage.** Layout A uses a text header line. A statement whose header only appears in a table is covered by the reader's table fallback, but the lines held with the document do not include tables. The signature is computed up front from the full document, so this is fine.
- **Credits definition.** Statements may total credits differently, for example excluding repayments. The warning is advisory only.

## Decisions

1. The pending payload per file also holds the extracted text lines, the layout signature, the statement totals, the effective override and the user's corrections, so a correction re-reads without the PDF.
2. A stored layout is looked up with `layout_signature` before reading. It is applied as the `LayoutOverride` and wins over defaults. The upsert on confirm updates only the fields the user corrected.
3. A layout is persisted on confirm only for files with user corrections and a non-null signature. Files without a header row store and match nothing.
4. The credits total is compared with the sum of refund and repayment rows, because statement "credits" totals normally include payments. The purchases total is compared with the purchase rows.
5. The correction is a plain form POST to `/import/correct` with a 303 back to the preview (works without HTMX). "Use the other date column" toggles earlier and later, and "There is no balance column" is one-way.
6. A totals warning is shown per file inside its section, is advisory and never disables the import.
7. The `statement_layout` table has `signature` (unique), nullable `date_choice` and nullable `has_balance_column`, with NULL meaning no override for that field. It is added in revision 0005.
