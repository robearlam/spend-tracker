# Build Record — T006: Transactions list and display formats

Task: T006
Run: RUN-2026-12-20-T006-BUILD
Date: 2026-12-20
Base commit: 26f4613fa2c383a2af48b7a76fdd0cb9fe926dd3

## Summary

`GET /transactions` now lists one calendar month at a time, with search, category and type filters, 50-row paging, a month picker and empty states. Amounts and dates go through the `money` and `date` filters, so a Settings change alters only the next render. `Site.transactions` is implemented, and the seven acceptance tests turned on pass unchanged. `transactions` and `transactions-phone` are delivered screens.

Slices, as planned:
- **Domain and filters.** `domain/months.py`, `TRANSACTIONS_PAGE_SIZE = 50`, and the `day_heading` filter, each with unit tests.
- **Repository and service.** `list_page`, `count_and_spend` and `month_range` run in SQL. `services/transactions.py` is read-only and never commits.
- **Route and templates.** `/transactions`, the page, the month picker, empty-state and `category_tag` macros, and the nav month carry. `app.js` gets an autosubmit handler.
- **Driver and acceptance.** The driver is in `tests/support/site.py`. The seven skip decorators are removed.
- **Screens.** Both screens are moved to `DELIVERED`.

Deviations and choices:
- **`month_options` not built.** The plan lists `month_options` on `TransactionList`. Nothing uses it, so I left it out. `MonthPicker` (`previous`, `next`, `month`) covers the picker.
- **Merchant is visually hidden.** The mockups show only the printed description, so the merchant is `sr-only` with `data-testid="merchant"`. Decision logged.
- **Hidden month input.** It always carries the resolved month, including `all`; the plan said to omit it for `all`. Decision logged.
- **Singular count.** One transaction reads "1 transaction · spend $X".
- **Month picker arrows have no `rel`.** `rel="next"` is reserved for the pagination link, which the driver follows.
- **Pagination links.** Prev and next carry `rel="prev"` and `rel="next"`.
- **Unused-name constants.** `PENDING_PASSWORDS` in `test_f01_login.py` is now unused and was left alone, as the plan says.
- **GBP test stays pending.** `test_f01_gbp_amounts_are_shown_with_pound_sign` (AT-003) keeps its skip.

## Files Changed

Source:
- `src/spend_tracker/domain/months.py` (new): `parse_month`, `month_of`, `month_bounds`, `shift_month`, `day_groups`.
- `src/spend_tracker/domain/thresholds.py`: `TRANSACTIONS_PAGE_SIZE`.
- `src/spend_tracker/db/repositories/transactions.py`: `TransactionFilters`, `TransactionRecord`, `month_range`, `list_page`, `count_and_spend`. `%` and `_` are escaped in the search.
- `src/spend_tracker/services/transactions.py` (new): `list_transactions`, `TransactionList`, `TransactionRow`, `MonthPicker`, `Pagination`, `CategoryOption`.
- `src/spend_tracker/web/routes/transactions.py` (new): the route and a `Links` helper that builds URLs keeping month and filters.
- `src/spend_tracker/app.py`: includes the router.
- `src/spend_tracker/web/formatting.py` and `templating.py`: `day_heading` filter.
- `src/spend_tracker/web/templates/transactions/index.html` (new).
- `src/spend_tracker/web/templates/macros/month_picker.html` and `empty_state.html` (new).
- `src/spend_tracker/web/templates/macros/tags.html`: `category_tag`, `refund_tag`, `repayment_tag`.
- `src/spend_tracker/web/templates/macros/icons.html`: `search`, `pencil`, `chevron-left`, `chevron-right`, `list`.
- `src/spend_tracker/web/templates/macros/nav.html` and `frame.html`: `?month=` carry for Dashboard, Transactions and Insights.
- `src/spend_tracker/web/templates/imports/_file_section.html`: uses `category_tag`.
- `src/spend_tracker/web/static/js/app.js`: `[data-autosubmit]` change handler.

Tests:
- New: `tests/unit/test_months.py`, `tests/unit/test_transactions_service.py`, `tests/integration/test_transactions_routes.py`, `tests/integration/test_transactions_browser.py`.
- `tests/unit/test_web_formatting.py`: `day_heading`.
- `tests/support/site.py` (`Site.transactions`) and `tests/support/html.py` (`rel_href`).
- `tests/screens/test_screens.py`: `transactions` and `transactions-phone` delivered.
- `tests/acceptance/test_f01_login.py` and `test_f02_import.py`: skip decorators deleted, nothing else.
- `factory/backlog/acceptance.toml`: seven tests enabled.

No schema change and no Alembic revision. No dependency changes. No CI changes.

## Validation Evidence

Each command run on its own from the project root.

- `uv run pytest tests/unit/test_transactions_service.py tests/unit/test_months.py tests/unit/test_web_formatting.py -q`: 90 passed.
- `uv run pytest tests/acceptance/test_f01_login.py tests/acceptance/test_f02_import.py -q`: 25 passed, 4 skipped (pending for other tasks, including AT-003).
- `uv run pytest tests/integration/test_transactions_routes.py -q`: 32 passed.
- `factory/validate build`: PASS.
- `factory/validate screens`: PASS (10 passed, 9 skipped). I read `factory/screens/transactions.png` and `transactions-phone.png` beside the mockups. Layout, components, states, month picker, filter row with search icon, chips, Refund tag, day headings, cards and pagination footer match. The seeded dataset has two November rows where the mockup shows 143, so rows and totals differ by data, not by markup.
- `factory/validate all` (final run): PASS (5/5).
  - lint: ruff, ruff format, lint-imports (4 contracts kept), bandit, repo hygiene.
  - typecheck: mypy strict, no issues in 136 source files.
  - build: PASS.
  - test: `uv run pytest`, 771 passed, 56 skipped.
  - screens: 10 passed, 9 skipped.

Validate-fix rounds: 2. Round 1 fixed ruff (ambiguous full-width and en-dash characters in tests, long lines) and two mypy errors. Round 2 fixed the remaining en-dash lint.

Browser tests (phone day headings, 44 px chips and full-width search, autosubmit, and no CSP console errors) ran in the `factory/validate test` run above.

## Acceptance Tests Enabled

All seven run unchanged (skip decorator deleted) and `enabled = true` in `factory/backlog/acceptance.toml`.

- AT-004 `test_f01_jpy_amounts_have_no_decimals`
- AT-005 `test_f01_changing_currency_never_changes_amounts`
- AT-007 `test_f01_dates_are_shown_in_the_chosen_format`
- AT-016 `test_f01_reset_password_command_sets_a_new_password`
- AT-027 `test_f02_pdf_without_transaction_lines_saves_nothing`
- AT-028 `test_f02_image_only_pdf_saves_nothing`
- AT-029 `test_f02_twelve_statements_are_previewed_and_imported_together`

AT-003 stays pending for T010.

## Standards Additions

For the milestone review to list:
- `data-testid` values on the transactions page: `tx-row` (with `data-id` and `data-kind`), `description`, `merchant`, `category`, `amount`, `edited`, `note`, `summary`, `range`, `month-picker`, `month-label`, `month-prev`, `month-next`.
- `[data-autosubmit]` on a `<select>` submits its form on change (`app.js`).
- Query parameters of `/transactions`: `month` (`YYYY-MM` or `all`), `q`, `category`, `type`, `page`.
- The `rel="next"` and `rel="prev"` attributes belong to pagination links only, because the driver follows `rel="next"`.
- Macros: `category_tag`, `refund_tag`, `repayment_tag`, `month_picker`, `empty_state`.
- `TRANSACTIONS_PAGE_SIZE` in `domain/thresholds.py`.

## Assumptions and Follow-ups

- Same-day rows on a phone render as separate cards. This is the accepted difference from the plan.
- The "To review" tag and the "Edited" and "Note" markers render nothing until T009, T012 and the review task fill them. The markup slots (`edited`, `note`) are in place, and T009 and T012 must not rename them.
- The edit button is a `disabled` placeholder until T009.
- The phone "To review" chip is omitted until flags exist.
- The phone filters are the category and type selects styled as chips.
- The Dashboard and Insights links carry `?month=`, but those routes ignore it until they are built.
