# Task Plan — T013: Import history, delete an import, and CSV export

Task: T013
Run: RUN-2026-12-21-T013-PLAN
Date: 2026-12-21

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

The user can open an Import history page (linked from Import) that lists every import with its date and time, file names, statement period and counts, and can delete one import with all its transactions after a confirmation, so the statement can be imported again while learned rules, merchant aliases, categories and statement layouts stay. Settings' "Export all transactions as CSV" becomes a working download of every transaction, with effective and original values, safe to open in a spreadsheet.

## Acceptance Criteria <!-- required -->

PRD acceptance test turned on: **AT-050** `test_f08_deleting_an_import_removes_its_transactions_but_keeps_rules` (`tests/acceptance/test_f08_editing.py`).

1. AT-050 passes after deleting only its `@pytest.mark.skip(reason=PENDING_IMPORTS)` decorator; `factory/backlog/acceptance.toml` has `enabled = true` for AT-050. No assertion, input or expected text changed.
2. `GET /import/history` (logged in) lists every `import_batch`, newest first (`created_at` desc, then `id` desc). Each row shows:
   - date and time imported: the date in the account's date format and `HH:MM UTC`;
   - every file name (mono), one per line;
   - the statement period (`<start> – <end>` in the account's date format) or muted `Not found`;
   - the counts worded `7 imported, 0 duplicates` (`1 duplicate` singular, thousands with commas), taken from `import_batch.imported_count` and `duplicate_count`, never recounted;
   - a **Delete this import** button.
   With no imports the page shows the empty state (title `No imports yet`, one sentence, button `Import statements` to `/import`).
3. The Import page (`/import`) shows an `Import history` link to `/import/history` in its page header, with or without recent imports.
4. `GET /import/history/{id}/delete` shows the question `Delete this import and its 52 transactions? This can't be undone.` with N = the number of transactions still belonging to that import (`1 transaction` singular), the import's file names, and Cancel / Delete. With `HX-Request` it returns the `<dialog>` fragment for `#dialog`; without it a full page. Unknown id → 404.
5. `POST /import/history/{id}/delete` (CSRF) deletes the batch; the database cascade removes all its transactions (with their edits and notes). Learned rules, merchant aliases, categories, starter-rule settings and statement layouts are untouched; other imports' transactions are untouched. Plain post → 303 to `/import/history?deleted=1`, which shows the success alert `Import deleted. You can import its statements again.`; HTMX post → 200 with `HX-Redirect` to the same URL. Unknown id → 404. Missing CSRF → 403.
6. After deleting an import, uploading the same PDF again previews every row as new (`7 to import` for the Layout A November statement).
7. `GET /settings/export.csv` (logged in) returns 200, `Content-Type: text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="spend-tracker-transactions.csv"`, a streamed body starting with a UTF-8 BOM, then the header row `ID,Date,Description,Merchant,Category,Type,Amount,Display amount,Note,Edited,Original date,Original amount,Original type,Import ID` and exactly one row per transaction, ordered by date then id.
8. CSV values: dates ISO `YYYY-MM-DD`; `Amount` and `Original amount` are the exact stored value as a two-decimal number without symbol or separators (`55.35`, `1234.56`, JPY `1500.00`); `Type`/`Original type` are `Purchase`, `Refund`, `Repayment`; `Display amount` uses the account's currency formatting as the UI shows it (`$55.35`, refund `−$15.00`); `Edited` is `yes`/`no`; `Note` empty when none.
9. Every CSV cell that starts with `=`, `+`, `-` or `@` is prefixed with `'` (`=SUM(A1)` → `'=SUM(A1)`); other cells are unchanged.
10. The Settings Export card's button becomes a link to `/settings/export.csv` with the same look and label (`Export all transactions as CSV`); it is no longer disabled.
11. All new routes redirect to `/login` (303) when logged out; both POSTs return 403 without a CSRF token.
12. The history page, its dialog and the Settings link follow the design standard at 1440 px and 390 px (table on desktop, stacked cards on phones, 44 px touch targets, tokens only, no inline script or `style=`).
13. Logs record only counts and ids (`Import deleted: batch 3, 7 transactions`; `CSV export: 7 transactions`), never file names, descriptions or amounts.
14. `factory/validate all` passes.

## Design <!-- required -->

### UI

**Import page** (`imports/index.html`): the header becomes a flex row: title + subtitle left, a ghost link right: `Import history` with `chevron-right` icon (`href="/import/history"`), text in `--color-accent-text`, 44 px tall under 768 px. No other change.

**Import history page** (`imports/history.html`, extends `frame.html`, `active = "import"`): max width 960 px (`max-w-240`, like Import), gap 20 px.
- Header: `<h1>` `Import history` (`--text-2xl`, bold) with muted subtitle `Every statement import. Deleting one removes its transactions so you can import it again.`; a ghost link `Import statements` to `/import` on the right.
- `?deleted=1` → `success_alert("Import deleted. You can import its statements again.")` above the card (only that value shows a message).
- Empty: card with `empty_state("import", "No imports yet", "Import your credit card statement PDFs and each import will be listed here.", "Import statements", "/import")`.
- List: one card (surface, border, `--radius-lg`, `--shadow-sm`) holding a table in the Transactions table style: uppercase 12 px headers `Imported`, `Files`, `Statement period`, `Transactions`, empty action header (`sr-only` "Actions"); 1 px row dividers; `tabular-nums`.
  - Row: `<tr data-testid="import-row" data-import-id="{{ id }}">`.
  - Imported cell: `<time datetime="{{ created_at.isoformat() }}">{{ created_at.date() | date(date_format) }}</time>` then muted `{{ created_at | time_utc }}` (`09:00 UTC`).
  - Files cell: each name in `<span data-testid="import-file" class="block break-all font-mono">`.
  - Period cell: two `<time>` elements joined by ` – `, or `<span class="text-ui-subtle">Not found</span>`.
  - Transactions cell: `<span data-testid="imported-count">7</span> imported, <span data-testid="duplicate-count">0</span> duplicates` (singular `duplicate` for 1; numbers `"{:,}"`).
  - Action cell (right-aligned): secondary button-styled link `Delete this import` with `trash` icon, `href` and `hx-get` = `/import/history/{id}/delete`, `hx-target="#dialog"`, `hx-swap="innerHTML"`, `data-dialog-open`, `data-testid="import-delete"`, `aria-label="Delete this import ({{ first file name }})"`; 36 px desktop, 44 px phone.
  - Under 768 px: `thead` hidden, each row a stacked card (`max-md:grid`, rounded, border, padding 12×16, 8 px gap), file names first, then date/time, period and counts as muted lines with inline labels (`max-md:` prefixed `Period:`/`Imported:` visually hidden on desktop), delete button full width at the bottom.
- `<div id="dialog"></div>` at the end of the content block.

**Delete question**: `imports/_delete_form.html` (shared), `imports/_delete_dialog.html` (`confirm_dialog("Delete import", "/import/history")` wrapping the form), `imports/delete.html` (full page, `max-w-120`, `<h1>Delete import</h1>`, card containing the form — same as `transactions/delete.html`).
- Form `method="post" action="/import/history/{id}/delete"`, hidden `csrf_token`.
- Muted box (`bg-ui-surface-muted`, rounded, 12×16 padding) listing the file names in mono and `Imported <date> <HH:MM UTC>`.
- Sentence (`data-testid="delete-import-question"`): `Delete this import and its {N} transaction(s)? This can't be undone.`
- Footer right: `Cancel` (secondary link to `/import/history`, `data-dialog-close`) and `Delete` (secondary button, `text-ui-danger`). Same classes as `transactions/_delete_form.html`.

**Settings** (`settings/index.html`): replace the disabled `<button>` in the Export card with `<a href="/settings/export.csv" download data-testid="export-csv" class="...same classes...">{{ icon("download", 16) }}<span>Export all transactions as CSV</span></a>` (no `disabled`/`aria-disabled`). Card text unchanged except listing the columns as `(date, description, merchant, category, type, amount, note and the original imported values)`.

**Formatting**: new Jinja filter `time_utc` in `web/formatting.py` (`datetime` → `"HH:MM UTC"`), registered where `money`/`date` are registered (`web/templating.py`).

### HTTP routes and forms

| Method | Path | Auth/CSRF | Response |
|---|---|---|---|
| GET | `/import/history` | login | 200 `imports/history.html`; `?deleted=1` shows the success alert |
| GET | `/import/history/{batch_id}/delete` | login | 200 `imports/_delete_dialog.html` if `HX-Request: true`, else `imports/delete.html`; 404 unknown |
| POST | `/import/history/{batch_id}/delete` | login + CSRF | 303 → `/import/history?deleted=1` (HTMX: 200 + `HX-Redirect`); 404 unknown; 403 no CSRF |
| GET | `/settings/export.csv` | login | 200 `StreamingResponse`, `text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="spend-tracker-transactions.csv"` |

`batch_id` is an `int` path parameter (a non-integer is FastAPI's 422; not tested further).

### Data model

No schema change and no Alembic revision. `transaction.import_batch_id` already has `ON DELETE CASCADE` (revision 0004) and every connection runs `PRAGMA foreign_keys=ON` (`db/engine.py`). `learned_rule`, `merchant_alias`, `category`, `starter_rule_setting` and `statement_layout` have no foreign key to `import_batch` or `transaction`, so they are untouched. M2's `flag` table will cascade from `transaction` without this code knowing.

### CLI

None.

## Approach <!-- required -->

Follow the existing layers and the T012 transaction-delete pattern.

**Domain** (`src/spend_tracker/domain/export.py`, new, pure):
- `CSV_HEADER: tuple[str, ...]` (the 14 column names above).
- `FORMULA_PREFIXES = ("=", "+", "-", "@")` and `escape_cell(value: str) -> str` (prefix `'` when `value[:1]` is one of them).
- `decimal_amount(amount_minor: int) -> str` → `f"{whole}.{fraction:02d}"` of a non-negative value (no separators).
- `@dataclass(frozen=True, slots=True) ExportTransaction` (id, date, description, merchant, category_name, type, amount_minor, note, edited, original_date, original_amount_minor, original_type, import_batch_id) and `export_cells(tx: ExportTransaction, currency: Currency) -> list[str]` building the row (type labels via `str.capitalize`, display amount via `format_money(-amount if refund else amount, currency)`, `yes`/`no`) and applying `escape_cell` to every cell.

**Errors** (`domain/errors.py`): `ImportNotFoundError(SpendTrackerError)` with `That import doesn't exist`.

**Repository** (`db/repositories/transactions.py`):
- `export_records(session: Session, chunk_size: int) -> Iterator[ExportTransaction]`: `select(Transaction, Category.name)` joined on category, ordered by `Transaction.date, Transaction.id`, `execution_options(yield_per=chunk_size)`; maps each row to the domain dataclass.
- `count_for_batch(session, batch_id) -> int` (SQL `count`).

**Services**:
- `services/imports.py` (extend the "looking back" section):
  - `ImportHistoryItem` dataclass (`batch_id`, `created_at: datetime`, `file_names: tuple[str, ...]`, `period: tuple[date, date] | None`, `imported_count`, `duplicate_count`).
  - `import_history(session) -> list[ImportHistoryItem]`: every batch, newest first; read only.
  - `DeleteImportPrompt` dataclass (`batch_id`, `created_at`, `file_names`, `transaction_count`) and `get_delete_import_prompt(session, batch_id)`; `ImportNotFoundError` when missing.
  - `delete_import(session, batch_id) -> int`: count live transactions, `session.execute(delete(ImportBatch).where(ImportBatch.id == batch_id))`; rowcount 0 → `ImportNotFoundError`; one `session.commit()`; log `Import deleted: batch %d, %d transactions`; return the count. No ORM relationship needed: the database cascade does the work, as the task requires.
- `services/export.py` (new, the module name ADR-002 reserves): `EXPORT_CHUNK_ROWS = 500` and `transactions_csv(session: Session) -> Iterator[str]`: reads the account currency eagerly (`imports.display_settings`), then returns a generator that yields `"\ufeff" + header line`, then one string per 500 rows written with `csv.writer` into an `io.StringIO` (`lineterminator="\r\n"`), and logs `CSV export: %d transactions` at the end. Read only, no commit.

**Web**:
- `web/routes/imports.py`: three routes above, a local `_is_htmx`/`_leave` pair (same body as in `routes/transactions.py`; no shared-helper refactor in this task), `DELETED_MESSAGE` constant, `ImportNotFoundError` → `HTTPException(404)`.
- `web/routes/settings.py`: `GET /settings/export.csv` returning `StreamingResponse(export.transactions_csv(session), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="spend-tracker-transactions.csv"'})`. FastAPI 0.168 keeps a `yield` dependency open until the streamed response is sent, so the request session is valid while the generator runs.
- Templates as in Design; `formatting.time_utc` filter.

**Driver** (`tests/support/site.py`), keeping the fixed return types:
- `import_history()` (add a docstring: "Every import as Import history lists it, newest first."): GET `/import/history`, assert 200, map each `import-row` element to `ImportRecord(id=attrs["data-import-id"], files=[nested import-file texts], imported=int(child_text("imported-count") without commas), duplicates=int(... "duplicate-count" ...), text=row.text)`.
- `delete_import(record)`: GET `/import/history/{record.id}/delete` (assert 200), POST it with the page's `csrf_token`, follow redirects, return `visible_text`.

**Acceptance**: delete the skip decorator on AT-050; if `PENDING_IMPORTS` is then unused, leave the constant (ruff does not flag an unused module constant) — do not edit anything else in the file. Set `enabled = true` for AT-050 in `factory/backlog/acceptance.toml`.

Why this shape: the cascade already exists, so delete is a single statement; counting before deleting gives the log and the question the same number; generating CSV in chunks keeps memory flat for 20,000 rows; putting escaping and cell formatting in `domain/` makes the injection rule a pure, table-tested function.

## Slices <!-- required -->

1. **Domain export helpers**: `domain/export.py` (`CSV_HEADER`, `escape_cell`, `decimal_amount`, `ExportTransaction`, `export_cells`) + `ImportNotFoundError`; unit tests `tests/unit/test_export.py`.
2. **Import history and delete services**: repository `count_for_batch`; `import_history`, `get_delete_import_prompt`, `delete_import` in `services/imports.py`; unit tests `tests/unit/test_import_history_service.py`.
3. **History page and delete routes**: routes in `web/routes/imports.py`, `time_utc` filter, templates `imports/history.html`, `_delete_form.html`, `_delete_dialog.html`, `delete.html`, header link on `imports/index.html`; integration tests `tests/integration/test_import_history_routes.py`; filter test added to `tests/unit/test_web_formatting.py`.
4. **Driver and AT-050**: implement `Site.import_history` / `Site.delete_import`; delete AT-050's skip decorator; `acceptance.toml` `enabled = true`.
5. **CSV export**: repository `export_records`; `services/export.py`; route `/settings/export.csv`; Settings template link; unit tests `tests/unit/test_export_service.py`; integration tests `tests/integration/test_export_routes.py`.
6. **Browser check and polish**: `tests/integration/test_import_history_browser.py` (dialog open/Esc/confirm); check desktop and phone layouts by hand against the design standard; `factory/validate all`.

## Test Plan <!-- required -->

| AC | Test |
|---|---|
| 1, 6 | `tests/acceptance/test_f08_editing.py::test_f08_deleting_an_import_removes_its_transactions_but_keeps_rules` (AT-050, decorator deleted only) |
| 2 | `test_import_history_routes.py`: two imports (Layout A November, then a second generated statement) → rows newest first; date `01/12/2026` and `09:00 UTC` from `FakeClock`; file names; period text; `7 imported, 0 duplicates`; a batch with 1 duplicate shows `1 duplicate`; a FakePdfExtractor statement without a period shows `Not found`; counts unchanged after deleting one transaction of the import (not recounted); empty state with no imports. Unit: `test_import_history_service.py::test_import_history_newest_first_with_batch_counts` |
| 3 | `test_import_history_routes.py::test_import_page_links_to_history` (`link_href(html, "Import history") == "/import/history"`, with and without imports) |
| 4 | `test_import_history_routes.py`: question text with `52`-style live count (`Delete this import and its 7 transactions? This can't be undone.`, and `6 transactions` after one transaction is deleted, `1 transaction` singular); `HX-Request` returns a fragment containing `<dialog` and no `<html`; plain GET returns the full page; unknown id → 404. Unit: `test_get_delete_import_prompt_counts_live_transactions`, `..._unknown_raises` |
| 5 | `test_import_history_routes.py`: POST → 303 `location == "/import/history?deleted=1"` and the follow-up shows the success alert; HTMX POST → 200 with `HX-Redirect`; unknown id → 404; without CSRF → 403 and nothing deleted. Unit `test_import_history_service.py`: `test_delete_import_removes_only_its_transactions` (two batches; the other's rows stay), `test_delete_import_keeps_rules_aliases_categories_layouts` (seed a learned rule, a merchant alias, a statement layout, an edited transaction with a note; all non-transaction rows survive), `test_delete_import_unknown_raises`, `test_delete_import_returns_count` |
| 7 | `test_export_routes.py::test_export_headers_and_one_row_per_transaction` (status, content type, disposition, BOM, header row, row count = 7 after one import, parsed with `csv.reader` over `response.content.decode("utf-8-sig")`) |
| 8 | `test_export_routes.py::test_export_exact_amounts_and_original_values` (after editing WINE CELLARS to 45.35 on 30/10/2026: `Amount 45.35`, `Original amount 55.35`, `Date 2026-10-30`, `Original date 2026-11-01`, `Edited yes`, `Display amount $45.35`; a refund row shows `Refund` and `−$15.00`). Unit `test_export.py`: `decimal_amount` table (0 → `0.00`, 5 → `0.05`, 5535 → `55.35`, 123456 → `1234.56`, 150000 → `1500.00`); `export_cells` for purchase / refund / repayment, AUD and JPY, note None → empty. Unit `test_export_service.py`: ordering by date then id, and more than 500 rows (501) yields every row once across two chunks |
| 9 | Unit `test_export.py::test_escape_cell` parametrised: `=SUM(A1)`, `+61`, `-5`, `@cmd` → prefixed; `SAFE`, empty string, `'=x` already quoted, ` =x` (leading space) unchanged. Integration `test_export_routes.py::test_export_escapes_formula_cells` (a transaction whose note is `=HYPERLINK("x")` via the edit drawer and a category renamed `+Fun`; the cells read `'=HYPERLINK("x")` and `'+Fun`) |
| 10 | `test_export_routes.py::test_settings_links_to_export` (`link_href(settings_html, "Export all transactions as CSV") == "/settings/export.csv"`, no `disabled` on it). Existing `tests/integration/test_settings.py` assertions on the disabled button (if any) are updated to the link |
| 11 | `test_import_history_routes.py` and `test_export_routes.py`: each route logged out → 303 to `/login`; both POSTs without token → 403 |
| 12 | `tests/integration/test_import_history_browser.py` (`@pytest.mark.browser`): open `Delete this import`, dialog shows the question, Esc closes it and focus returns to the button, confirm deletes and shows the alert, no CSP console errors; viewport 390 px renders rows as cards with a full-width delete button. Reviewer checks both widths against the design standard |
| 13 | `test_import_history_service.py::test_delete_import_logs_counts_only` and `test_export_service.py::test_export_logs_count_only` with `caplog`: no file name, description or amount in any record |
| 14 | `factory/validate all` |

## Risks

- **Streaming with the request session**: if the `yield` dependency closed the session before the body was sent, the generator would still work (SQLAlchemy reopens a connection) but outside the request's unit of work. The integration tests read the whole body, so a failure shows up; fallback is to build the CSV chunks from the same query inside the route's call without changing the contract.
- **SQLite cascade**: relies on `PRAGMA foreign_keys=ON` on every connection; the unit test runs on `db_session` (built with `make_engine`, so pragmas apply) and asserts the transactions really go.
- **Stale identity map**: after a Core `DELETE`, ORM objects for the deleted transactions could linger in the session; the service returns only counts and the request ends, so nothing reads them.
- **AT-050 seed**: the test edits WINE CELLARS to Gifts & Charity before deleting; the learned rule has no FK to the import, so it survives. If the rules page listed rules only with matches, the assertion could fail — `site.rules()` reads `/categories?source=all`, which lists every rule.
- **Existing Settings test**: a T003 test may assert the Export button is disabled; Build updates it to the new link (behaviour change this task owns), not an acceptance test.
- **Formula escape on numbers**: amounts are positive by design, so `-` escaping never corrupts the numeric `Amount` columns; this holds only while amounts stay unsigned in the CSV.

## Decisions

Each one is also recorded with `factory-state decision add` (T013, Plan).

- The delete question counts the transactions still in the import (live), while history columns show `import_batch` counts — the question must state what will be deleted; the task forbids recounting history.
- Routes `GET /import/history`, `GET`/`POST /import/history/{batch_id}/delete`; success redirects 303 to `/import/history?deleted=1` with `Import deleted. You can import its statements again.` — mirrors T012's transaction delete and post/redirect/get.
- History is one page, newest first, no pagination — about 120 imports in 10 years.
- Import time shown as the account-format date plus `HH:MM UTC` via a `time_utc` filter — times are stored in UTC and there is no time-zone setting.
- Counts worded `7 imported, 0 duplicates` (singular `1 duplicate`) — the PRD example's wording.
- CSV columns `ID, Date, Description, Merchant, Category, Type, Amount, Display amount, Note, Edited, Original date, Original amount, Original type, Import ID`; ISO dates, unsigned exact two-decimal amounts with Type carrying the sign, `Display amount` in the account's money format — unambiguous round-trip, safe from the `-` escape, and the currency formatting the task asks for.
- UTF-8 BOM, ordered by date then id, streamed 500 rows per chunk — spreadsheets need the BOM for symbols and `−`; chunks keep memory flat.
- Formula escaping prefixes `'` for exactly `=`, `+`, `-`, `@` on every cell — the ADR-004 wording, no per-column rules.
- Import page header gets an always-visible `Import history` ghost link; each row has a secondary `Delete this import` button opening a confirm dialog with a danger `Delete` — reachable with no recent imports; destructive actions confirmed in a dialog.
- New `ImportNotFoundError` (`That import doesn't exist`) → 404 on both the question and the delete — same shape as the other not-found errors.
