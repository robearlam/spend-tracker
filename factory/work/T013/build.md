# Build Record — T013: Import history, delete an import, and CSV export

Task: T013
Run: RUN-2026-12-21-T013-BUILD
Date: 2026-12-21

## Summary <!-- required -->

Built every slice of the plan in order.

- **Domain**: `domain/export.py` holds `CSV_HEADER`, `escape_cell`, `decimal_amount`, `ExportTransaction` and `export_cells`. `ImportNotFoundError` ("That import doesn't exist") was added to `domain/errors.py`.
- **Import history and delete**:
  - `services/imports.py` gained `import_history`, `get_delete_import_prompt` and `delete_import`.
  - `delete_import` is a single Core `DELETE` of the batch; the existing `ON DELETE CASCADE` removes the transactions. It commits once and logs counts only.
  - `db/repositories/transactions.py` gained `count_for_batch`.
- **Routes and templates**:
  - `GET /import/history`
  - `GET /import/history/{id}/delete` (dialog fragment with `HX-Request`, full page otherwise)
  - `POST /import/history/{id}/delete` (303 to `/import/history?deleted=1`, or 200 with `HX-Redirect` for HTMX)
  - Templates `imports/history.html`, `_delete_form.html`, `_delete_dialog.html`, `delete.html`, and an `Import history` link in the Import page header.
  - New `time_utc` Jinja filter.
- **CSV export**:
  - `db/repositories/transactions.export_records` streams rows with `yield_per`.
  - `services/export.transactions_csv` yields a BOM plus header line, then one string per 500 rows.
  - `GET /settings/export.csv` returns a `StreamingResponse` with the attachment headers.
  - The Settings Export button is now a real link with the same look.
- **Tests**: `Site.import_history` and `Site.delete_import` are implemented in the driver. AT-050 is enabled by deleting only its skip decorator. The T003 Settings test that asserted the disabled button now expects the link.
- No schema change, no Alembic revision, no dependency change, no CI change.

## Files Changed <!-- required -->

Source:
- `src/spend_tracker/domain/export.py` (new)
- `src/spend_tracker/domain/errors.py`
- `src/spend_tracker/services/export.py` (new)
- `src/spend_tracker/services/imports.py`
- `src/spend_tracker/db/repositories/transactions.py`
- `src/spend_tracker/web/routes/imports.py`
- `src/spend_tracker/web/routes/settings.py`
- `src/spend_tracker/web/formatting.py`
- `src/spend_tracker/web/templating.py`
- `src/spend_tracker/web/templates/imports/history.html` (new)
- `src/spend_tracker/web/templates/imports/_delete_form.html` (new)
- `src/spend_tracker/web/templates/imports/_delete_dialog.html` (new)
- `src/spend_tracker/web/templates/imports/delete.html` (new)
- `src/spend_tracker/web/templates/imports/index.html`
- `src/spend_tracker/web/templates/settings/index.html`

Tests and factory:
- `tests/unit/test_export.py` (new)
- `tests/unit/test_import_history_service.py` (new)
- `tests/unit/test_export_service.py` (new)
- `tests/unit/test_web_formatting.py`
- `tests/integration/test_import_history_routes.py` (new)
- `tests/integration/test_export_routes.py` (new)
- `tests/integration/test_import_history_browser.py` (new)
- `tests/integration/test_settings.py` (the disabled-button assertions now check the link)
- `tests/support/site.py` (`import_history`, `delete_import`)
- `tests/acceptance/test_f08_editing.py` (AT-050 decorator deleted, plus the `pytest` import that became unused)
- `factory/backlog/acceptance.toml` (AT-050 `enabled = true`)
- `factory/work/T013/build.md`

## Validation Evidence <!-- required -->

Final pass, from the project root:

| Command | Result |
|---|---|
| `factory/validate all` | PASS (5/5) |
| lint (ruff, ruff format, lint-imports, bandit, hygiene) | PASS: 4 import contracts kept, repository hygiene clean |
| typecheck (mypy strict) | PASS: 185 source files, no issues |
| build | PASS |
| test (`uv run pytest`) | PASS: 1358 passed, 31 skipped (pending PRD tests for later features), 0 failed |
| screens | PASS: 14 passed, 5 skipped (F7 insights, pending) |

New tests added by this task:
- Unit: 8 `escape_cell` cases and 5 `decimal_amount` cases, the `export_cells` rows, history and delete service tests, export service tests including 501 rows over two chunks, and `time_utc`.
- Integration routes: 15 history and delete tests and 7 export tests, including formula escaping, the CSRF 403, the logged-out 303, 404s, `HX-Redirect` and the fragment vs full page.
- Browser: 3 tests. Escape closes the dialog and focus returns to the button; confirming deletes and shows the alert; at 390 px the rows are cards with a full-width 44 px delete button. There were no console or CSP errors.

Validate-fix rounds: 3 (the first two `factory/validate all` runs and a targeted `ruff check --fix` for one import-order finding, then the final PASS).
1. The first run failed on one E501, an unused `pytest` import, an import-order finding, DTZ001, five mypy errors on a test helper, and one browser assertion (button width 298 against a hard-coded 300).
2. The second run failed only on an import-order blank line.
3. The third run passed.

No screen mockup is named for this task, so no screenshot test was added.

## Acceptance Tests Enabled <!-- required -->

- **AT-050** `test_f08_deleting_an_import_removes_its_transactions_but_keeps_rules` in `tests/acceptance/test_f08_editing.py`. Only the `@pytest.mark.skip(reason=PENDING_IMPORTS)` decorator was deleted, and `enabled = true` is set in `factory/backlog/acceptance.toml`. It passes. Ruff F401 forced removal of the now-unused `import pytest` in that file; no assertion, input or expected text changed. `PENDING_IMPORTS` is left in place as the plan says.

## Assumptions and Follow-ups

- The `<time datetime>` for the Imported cell carries the full ISO timestamp (`2026-12-01T09:00:00+00:00`), as the plan's template does. Integration tests assert on that.
- `Site.import_history` assumes the history page lists names in `import-file` elements and reads counts through `imported-count` and `duplicate-count`. The Page contract in the driver docstring is unchanged.
- The CSV streams from the request's session (FastAPI keeps the `yield` dependency open until the body is sent). The integration tests read the whole body and pass, so the plan's fallback was not needed.

## Standards Additions

- `data-testid` values: `import-row` (with `data-import-id`), `import-file`, `imported-count`, `duplicate-count`, `import-delete`, `delete-import-question`, `delete-import-file`, `export-csv`.
- New routes: `GET /import/history`, `GET` and `POST /import/history/{batch_id}/delete`, `GET /settings/export.csv`.
- Jinja filter `time_utc` (`web/formatting.py`).
- Error `ImportNotFoundError` ("That import doesn't exist").
- CSV column list and the formula-escape rule (`domain/export.py`).
