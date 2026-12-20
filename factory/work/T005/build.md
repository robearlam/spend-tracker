# Build Record — T005: Import: upload, preview and confirm

Task: T005
Run: RUN-2026-12-20-T005-BUILD
Date: 2026-12-20

## Summary

Built the whole plan in its ten slices, in one pass, committed as `70634c1`.

- **Domain:** `domain/merchant.py` (`normalise_merchant`, the heuristics from the plan's decision), new thresholds (`MAX_UPLOAD_FILES`, `MAX_UPLOAD_FILE_BYTES`, `MAX_UPLOAD_BODY_BYTES`, `PENDING_IMPORT_MINUTES`, `MERCHANT_SUBURB_MIN_WORDS`) and the six new error classes.
- **Schema:** models `ImportBatch`, `Transaction`, `PendingImport`; revision `0004_create_import_tables.py` with the four ADR-004 transaction indexes.
- **Service and repository:** `services/imports.py` (`preview_import`, `get_preview`, `confirm_import`, `cancel_import`, `get_import_summary`, `recent_imports`, `display_settings`, `import_category`); `db/repositories/transactions.py` (spend per month and repayments, aggregated in SQL).
- **Web:** `web/routes/imports.py` (six routes), `web/uploads.py` (64 KB chunks, 10 MB checked while reading, lazy generator), `web/formatting.py` (`money`, `date`, `month_label` filters), a request-body cap in the CSRF middleware (413).
- **Templates and JS:** `imports/index.html`, `preview.html`, `_file_section.html`, `done.html`; macros `tags.html` (file badge, pill, type tag, stat card), `error_panel` in `alert.html`, icons `x` and `chevron-down`; `app.js` file list, remove, drag and drop and the reading state.
- **Driver and tests:** `Site.upload` and `Site.confirm`, `elements_with_testid` and `read_preview`, `Builders.seed_design_dataset()`, a `live_app` fixture and `log_in_existing` helper, the four import screens moved to DELIVERED.
- The five acceptance tests passed unmodified the first time they ran against the real pdfplumber adapter.

Screens: I compared `factory/screens/import-*.png` with the mockups at 1440 px. They match apart from the omissions the plan lists (duplicates stat and section, column override, totals warning, review-flag card, Flagged column, "Categorised automatically" row) and the added per-row merchant line and Category column the plan specifies. No phone mockups exist; the browser test asserts no horizontal scroll at 390 px on upload, preview and done pages.

Fix pass: none (first pass). Validation took no fix rounds beyond lint formatting and mypy typing fixes made before the final run.

## Files Changed

Source:
- `src/spend_tracker/domain/merchant.py` (new)
- `src/spend_tracker/domain/thresholds.py`, `domain/errors.py`
- `src/spend_tracker/db/models.py`, `db/migrations/versions/0004_create_import_tables.py` (new), `db/repositories/__init__.py` and `db/repositories/transactions.py` (new)
- `src/spend_tracker/services/imports.py` (new)
- `src/spend_tracker/pdf/extractor.py` (pins the `pdfminer` logger to WARNING)
- `src/spend_tracker/web/routes/imports.py` (new), `web/uploads.py` (new), `web/formatting.py` (new), `web/templating.py`, `web/middleware.py` (body cap), `app.py`
- `src/spend_tracker/web/templates/imports/{index,preview,_file_section,done}.html` (new), `templates/macros/tags.html` (new), `macros/alert.html`, `macros/icons.html`
- `src/spend_tracker/web/static/js/app.js`

Tests:
- `tests/unit/test_merchant.py`, `test_imports_service.py`, `test_web_formatting.py` (new); `test_html_helpers.py`
- `tests/integration/test_import_routes.py`, `test_import_browser.py`, `test_design_dataset.py` (new); `test_migrations.py`
- `tests/acceptance/test_f02_import.py` (five skip decorators removed, nothing else)
- `tests/support/site.py`, `html.py`, `builders.py`, `browser.py`; `tests/screens/test_screens.py`

Factory: `factory/backlog/acceptance.toml` (AT-020 to AT-024 enabled), `factory/decisions.md` (four Build decisions).

No CI workflow changes. No new dependencies.

## Validation Evidence

All run from the project root, final run after the commit's last edit:

- `factory/validate lint`: PASS (ruff check, ruff format --check, lint-imports 4 contracts kept, bandit, repo hygiene clean)
- `factory/validate typecheck`: PASS (mypy strict, 123 source files, no issues)
- `factory/validate build`: PASS (CSS and vendored JS built)
- `factory/validate test`: PASS (574 passed, 68 skipped; the skips are the pending acceptance tests of later tasks)
- `factory/validate screens`: PASS (7 passed, 12 skipped; `import-upload`, `import-preview`, `import-error`, `import-done` rendered to `factory/screens/`)
- `factory/validate all`: PASS (5/5)

New tests added (counts from the runs above): 26 service unit tests, 13 formatting tests, 44 route integration tests, 7 browser tests, 2 dataset tests, plus the merchant table-driven tests, four html helper tests and one migration test.

Before the final run, `factory/validate lint` failed on formatting and four ruff findings and `typecheck` failed on `rowcount` typing and two `Any` returns in tests; all fixed (round 1 of 3), then everything passed.

## Acceptance Tests Enabled

In `factory/backlog/acceptance.toml` (`enabled = true`) and with the skip decorator deleted in `tests/acceptance/test_f02_import.py`:

- AT-020 `test_f02_layout_b_example`
- AT-021 `test_f02_layout_c_example`
- AT-022 `test_f02_foreign_currency_amount_is_ignored`
- AT-023 `test_f02_numeric_dates_are_read_month_first_for_us_users`
- AT-024 `test_f02_numeric_dates_are_read_day_first_for_other_users`

All five pass, assertions untouched. The other tests in that module stay skipped (T006, T007, T010).

## Assumptions and Follow-ups

Assumptions (carried from the plan and decisions log):
- The request-body cap (24 x 10 MB + 1 MB, 413) goes beyond the task text; it is tested by lowering the constant, not by sending 240 MB.
- Merchant normalisation is conservative and has no place-name list: `SQ *BLUE BIRD CAFE` becomes `BLUE BIRD`; without a processor prefix a trailing suburb stays (`EXAMPLE SUPERMARKET NORTHTOWN`). T009 and T012 let the user correct names.
- Upload error wording is assumed: `<name> isn't a PDF`, `You can upload up to 24 files at a time`, `<name> is larger than 10 MB`, `Choose at least one PDF`, `This preview has expired. Upload your statements again.`
- Interpretation panel wording is assumed (plan).

Decisions made during Build (logged with `factory-state decision add`):
- `pdfminer` logs the text it reads at DEBUG, so its logger is pinned to WARNING in the adapter module; otherwise statement text reached the logs at a lowered root level.
- The upload route accepts `list[UploadFile | str]` because browsers send an empty string part when no file is chosen; FastAPI would otherwise answer 422.
- The file count and Read statements row is hidden by JS until a file is chosen (visible without JS), to match the import-error mockup.
- The preview screenshot grows the viewport to the page height so the sticky bar ends the page; screenshots use `animations="disabled"`.

Follow-ups:
- `Builders.seed_design_dataset()` seeds three small statements, not the mockups' 1,486 transactions; later screens (dashboard, transactions) will extend it.
- The Recent imports table lacks the Flagged column until M2.
- Concurrent double confirm relies on the delete-then-check row count; under SQLite's write lock a second request errors or reports expiry, never saves twice (single-user app, not load tested).

## Standards Additions

- `data-testid` values on the import pages (the `Site` driver reads them): `tx-row`, `description`, `merchant`, `kind`, `category`, `amount`, `date-column`, `unreadable-line`, `file-name`, `file-section`, `spend-added`. `warning` is reserved for T007.
- Data attributes read by `app.js` on the upload form: `data-upload-form`, `data-file-input`, `data-drop-zone`, `data-file-list`, `data-file-count`, `data-submit-button`, `data-upload-actions`, `data-remove-file`.
- Template location convention: partials of a page live beside it as `_<thing>.html` and are included once per item (`imports/_file_section.html`); shared pieces live in `templates/macros/` (`tags.html`: `file_badge`, `pill`, `tx_type_tag`, `stat_card`; `alert.html`: `error_panel`).
- Jinja filters `money`, `date`, `month_label` (`web/formatting.py`) are the only way templates format amounts, dates and months.
- Tailwind note: the token file overrides Tailwind's type scale, so `text-sm` is 13 px and `text-2xl` 28 px; the 16 px token size is written `text-(length:--text-md)`.
- Logging: the `pdfminer` logger is pinned to WARNING in `pdf/extractor.py`.
- Test support: `live_app` fixture (the app `live_server` serves), `log_in_existing(page)`, `elements_with_testid`, `read_preview`.
