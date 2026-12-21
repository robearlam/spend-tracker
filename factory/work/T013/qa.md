# QA Review — T013: Import history, delete an import, and CSV export

Task: T013
Run: RUN-2026-12-21-T013-QA
Date: 2026-12-21
Base commit: df554ae15ae126fa27bb5f6abd52a6617b11d883 (reviewed `df554ae..HEAD`, HEAD 0222443)

## Verdict

**Pass With Minor Issues**

Every acceptance criterion in the task and the plan is met and has test evidence. `factory/validate all` passes when I run it again: lint, typecheck, build, test (1358 passed, 31 skipped) and screens (14 passed, 5 skipped). There are no blocking issues. Three Low non-blocking items and two spec questions are listed under Issues.

## Acceptance Criteria Review

Task file criteria:

| Criterion | Result | Evidence |
|---|---|---|
| AT-050 enabled (skip decorator deleted, nothing else changed) and passes | Met | `git diff` of `tests/acceptance/test_f08_editing.py` shows only the `@pytest.mark.skip(reason=PENDING_IMPORTS)` line removed, plus `import pytest`, which became unused (ruff F401). No assertion, input or expected text changed. `acceptance.toml` AT-050 has `enabled = true`. The test passes in `factory/validate test`. |
| History page and confirm dialog follow the design standard at desktop and phone width | Met (by code review; no mockup exists) | `imports/history.html`: max width 960 px (`max-w-240`), card is surface/border/`rounded-lg`/`shadow-sm`, uppercase 12 px headers with the same `tracking-[.04em]` as the Transactions table, `tabular-nums`, mono file names, token colours only (`ui-*`), no `style=` or inline script. Phone layout: `thead` hidden, rows become `max-md:grid` cards, full-width 44 px delete button. The dialog reuses the `confirm_dialog` macro. Cancel is secondary and Delete is secondary with `text-ui-danger`, the same as T012. The browser test `test_a_phone_shows_cards_with_a_full_width_delete_button` asserts height >= 44 and full width. There is no screen test for this page because the design has no mockup for it. |
| Integration: login required, delete needs CSRF, unknown import 404, CSV header / one row per tx / exact amounts / escaped formula cells | Met | `test_import_history_routes.py`: `test_logged_out_visitors_are_sent_to_login` (all three routes), `test_deleting_needs_a_csrf_token_and_deletes_nothing`, `test_unknown_imports_answer_404` (GET plain, GET HTMX, POST). `test_export_routes.py`: logged out 303, headers + BOM + header row + row count, `test_export_exact_amounts_and_original_values`, `test_export_escapes_formula_cells`, `test_a_category_name_starting_with_a_plus_is_escaped`. |
| Deleting an import leaves other imports' transactions untouched | Met | Unit `test_delete_import_removes_only_its_transactions`, integration `test_deleting_one_import_leaves_the_other`. |
| `factory/validate all` passes | Met | Re-run by QA: `RESULT: PASS (5/5 passed)`. |

Plan criteria (AC1–14):

- **AC1**: see AT-050 above.
- **AC2** (history list, ordering, date/time, files, period or `Not found`, saved counts, singular `duplicate`, empty state): Met.
  - `import_history` orders by `created_at desc, id desc`.
  - Tests: `test_a_row_shows_when_what_and_how_many`, `test_the_date_follows_the_account_date_format`, `test_newest_import_comes_first_and_a_missing_period_is_not_found`, `test_one_duplicate_is_worded_in_the_singular`, `test_the_counts_are_the_saved_ones_not_a_recount`, `test_the_empty_state_points_to_import`, and unit `test_import_history_newest_first_with_batch_counts`, which covers the id tie-break.
- **AC3** (Import page link): Met. `test_the_import_page_links_to_history` checks the link with and without imports.
- **AC4** (live-count question, singular, fragment vs page, 404): Met. `test_the_question_counts_the_live_transactions` covers 7, 6 and 1. `test_the_dialog_is_a_fragment_and_the_plain_page_is_complete`.
- **AC5** (cascade delete keeps rules, aliases, categories and layouts; 303 + alert; HTMX `HX-Redirect`; 404; 403): Met.
  - `delete_import` is a single Core `DELETE` on `import_batch`. The cascade relies on `transaction.import_batch_id ON DELETE CASCADE` and `PRAGMA foreign_keys=ON` (`db/engine.py:18`).
  - `test_delete_import_keeps_rules_aliases_categories_layouts` covers an edited transaction with a note, a learned rule, an alias, a layout and the category count.
  - Route tests cover the 303 + alert, `HX-Redirect`, 404 and 403.
- **AC6** (re-import previews as new): Met through AT-050.
- **AC7** (CSV status, content type, disposition, BOM, header, one row per tx, date then id order): Met. `test_export_headers_and_one_row_per_transaction` and unit `test_rows_are_ordered_by_date_then_id`. The inner join on `category` cannot drop rows because `transaction.category_id` is NOT NULL (`models.py:105`).
- **AC8** (ISO dates, unsigned exact amounts, JPY `1500.00`, type labels, display amount with `−`, Edited yes/no, empty note): Met. Unit `test_export.py` (decimal table, purchase/refund/repayment, JPY, edited) and integration `test_export_exact_amounts_and_original_values`.
- **AC9** (formula escape `=`, `+`, `-`, `@`): Met. `test_escape_cell` is parametrised and covers the leading-space and already-quoted cases. `test_every_cell_is_escaped`, plus two integration tests.
- **AC10** (Settings link, not disabled): Met. `test_settings_links_to_export`, and `test_settings.py` was updated (a T003 integration test, not an acceptance test).
  - `factory/validate screens`: I compared `factory/screens/settings.png` with `factory/design/screens/settings.png`. The Export card has the same layout, button style, icon and label. The Display card above it was added by T003, as the design standard requires. The card text now lists the CSV columns, as the plan specifies. There are no off-token colours or missing components.
- **AC11** (logged-out 303 on all routes; 403 without CSRF): Met. The plan says "both POSTs", but there is only one new POST. The export route is a GET.
- **AC12** (design at 1440/390, tokens only, no inline script/`style=`): Met by code review and browser tests (see the task criterion above).
- **AC13** (logs counts and ids only): Met. `test_delete_import_logs_counts_only` and `test_export_logs_count_only`.
- **AC14**: Met.

`factory/validate screens` was run (14 passed, 5 skipped as pending F7). The task names `import-done.png` and `settings.png` only "for the components". The Import-done screen is unchanged by this diff.

## Correctness Pass Findings

1. **settings.py:71: streaming CSV with the request-scoped session may be truncated.** **Rejected.**
   - The locked FastAPI is 0.168.3 (`uv.lock:355`), and `pyproject.toml` requires `fastapi>=0.168.3`.
   - In the installed `fastapi/routing.py:161-166`, request-scoped yield dependencies live on `request_stack`, and that stack is exited only after `await response(scope, receive, send)`. So `get_session`'s `with` block stays open until the whole streamed body has been sent.
   - The threadpool concern does not apply. Sync dependencies and sync routes in this app already use the session across threadpool threads, and Starlette iterates the generator one step at a time, never concurrently.
   - Coverage: the unit test `test_more_than_one_chunk_yields_every_row_once` covers 501 rows over two chunks. The integration export already streams more than one chunk: the header chunk is yielded before any row query runs, so the query executes after the route has returned.
   - No defect under the pinned version. A 501-row HTTP test would be a nice extra, but nothing requires it.
2. **domain/export.py:59: formula escape misses a leading `\t` and `\r`.** **Spec question, non-blocking.** ADR-004 (line 35) and plan AC9 name exactly `=`, `+`, `-`, `@` and say other cells are unchanged. Resolution is recorded in the decision log (T013, QA). It could be widened in a later task.
3. **settings.py:71: export lacks `Cache-Control: no-store`.** **Confirmed, Low, non-blocking.** No route in the app sets Cache-Control, so this is not a regression. It is not required by any criterion. The app is single-user and self-hosted. Still worth adding for a file that holds every transaction.
4. **routes/imports.py:161: unknown id on the HTMX delete dialog gives a bare 404, so there is no feedback on a stale tab.** **Confirmed, Low, non-blocking.** This is the same pattern as every T012 transaction route (`routes/transactions.py:209-346`), and the app has no HTMX error handler. It is an edge case outside normal use: the user would have to delete the import in another tab first. AC4 and AC5 require the 404.
5. **routes/imports.py:146: `deleted=1` alone shows the "Import deleted" alert.** **Spec question, non-blocking.** It is the recorded post/redirect/get decision and mirrors T012. The message is harmless. Resolution is recorded in the decision log (T013, QA).

## Issues

Blocking: none.

Non-blocking:

| # | Severity | Issue | Why it doesn't block |
|---|---|---|---|
| 1 | Low | `GET /settings/export.csv` sends no `Cache-Control: no-store` (`web/routes/settings.py:71`). | No criterion requires it. No route in the app sets cache headers. Single-user self-hosted app. |
| 2 | Low | HTMX GET or POST for an import that no longer exists returns a bare 404, so the click silently does nothing (`web/routes/imports.py:161,180`). | Stale-tab edge case. The 404 is what AC4 and AC5 ask for. It matches the existing T012 routes. |
| 3 | Low | The only HTTP-level export test has 4 rows. The 501-row, two-chunk case is covered only at the service level (`tests/unit/test_export_service.py`). | The streaming lifetime is confirmed from the locked FastAPI source, and the integration test already queries after the route returns. |
| 4 | Spec question | Formula escaping does not cover a leading tab or CR (correctness finding 2). | Matches ADR-004 and AC9 exactly. Decision recorded. |
| 5 | Spec question | `?deleted=1` shows the alert without a delete (correctness finding 5). | Recorded post/redirect/get decision. Decision recorded. |

Note: Build also removed `import pytest` from `test_f08_editing.py`. That goes beyond "delete the decorator only", but the import had become unused and ruff F401 forced the removal. No test content changed, so this is not an issue.

### Follow-ups

Candidate follow-up task, "Hardening downloads and stale HTMX actions":

- add `Cache-Control: no-store` to the CSV export, and possibly to authenticated pages generally;
- add an app-wide `htmx:responseError` handler in `static/js/app.js` that shows an error toast or reloads on 404, covering both import and transaction actions;
- consider widening the formula-escape set to include a leading tab and CR, which needs an ADR-004 amendment;
- add a >500-row export test through `TestClient`.

## Test Coverage Review

- **Domain**: `escape_cell` (8 cases, including empty, leading space and already quoted), `decimal_amount` (0, 5, 5535, 123456, 150000), `export_cells` for purchase, refund, repayment, edited, JPY and escaping in every column. Each of these would fail without the change.
- **Services**: history ordering with the id tie-break, saved vs live counts, prompt live count and unknown, delete returns its count, only its own transactions go, non-transaction tables survive, unknown raises, logs contain counts only. The export service is tested for the BOM header, ordering, the 501-row two-chunk case and count-only logging. All run on a real migrated SQLite database (`db_session`), so the FK cascade is exercised.
- **Routes**: success, logged-out 303, missing-CSRF 403 and 404 for every new route. HTMX fragment vs full page, `HX-Redirect`, and the alert shown only for `deleted=1`.
- **Browser**: three Playwright tests cover dialog open and Escape with focus return, confirm and alert, and the 390 px card layout, all with console/CSP error capture. `factory/validate test` reports these as part of the 1358 passed / 31 skipped totals. The output I saw was truncated, so I could not confirm they ran rather than being among the skips. Build reports they ran and passed. AC12 depends on them together with the code review above.
- **Acceptance**: AT-050 is active and passes. No other acceptance test file was touched, and no active test's assertions changed.
- **Shared fakes (D-044)**: the changed acceptance test defines no stand-ins. The browser integration test builds `Site` with a local `_no_app_factory` that raises. That is a test-support callable, not a stand-in of an internal interface (`Clock`, `PdfExtractor`, a service or a repository), and the file is not an acceptance test. It uses the shared `FakeClock`.
- **CI**: no change under `.github/`.
