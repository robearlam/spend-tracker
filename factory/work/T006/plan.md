# Task Plan — T006: Transactions list and display formats

Task: T006
Run: RUN-2026-12-20-T006-PLAN
Date: 2026-12-20

## Goal

After an import the user can open Transactions and see their data one calendar month at a time. They can search it, filter it by category and type, and page through it. Amounts and dates show in the account's currency and date format. Changing those in Settings changes only the display, on the next request. This task also makes `Site.transactions` real, which lets seven pending acceptance tests run.

## Acceptance Criteria

Acceptance tests turned on (delete the `@pytest.mark.skip` line only; assertions untouched):

- AT-004: `test_f01_jpy_amounts_have_no_decimals` shows `¥1,500` on `/transactions?month=2026-11`.
- AT-005: `test_f01_changing_currency_never_changes_amounts` shows `$54.20` after AUD to NZD.
- AT-007: `test_f01_dates_are_shown_in_the_chosen_format` shows `04/03/2026`, then `03/04/2026` after the Settings change.
- AT-016: `test_f01_reset_password_command_sets_a_new_password` lists `$54.20` after the reset.
- AT-027: `test_f02_pdf_without_transaction_lines_saves_nothing`.
- AT-028: `test_f02_image_only_pdf_saves_nothing`.
- AT-029: `test_f02_twelve_statements_are_previewed_and_imported_together`.

AT-003 (GBP, which also needs the dashboard) stays pending for T010. Its `PENDING_FORMAT` constant stays.

Criteria:

1. `GET /transactions` lists the transactions of one month: the effective `date`, grouped by calendar month. It is ordered by date descending, then id descending.
   - `month` omitted or unknown means the latest month with data.
   - `month=YYYY-MM` for a month between the first and last month with data shows that month, even when it has no rows.
   - `month=all` shows every month.
   - An unknown month is one that is malformed or outside the first-to-last range. It falls back to the latest month with data.
2. Filters combine with AND.
   - `q` searches description and merchant name, case-insensitively. `%` and `_` are literal.
   - `category=<id>` filters by category. A non-numeric or unknown id is ignored.
   - `type=purchase|refund|repayment` filters by type. Any other value means All types.
   - `page=<n>` gives 50 rows per page. Page 0, a non-number or a page past the end is clamped to the first or last valid page.
3. Each row shows:
   - `<time datetime="YYYY-MM-DD">` in the account's date format;
   - the printed description in mono;
   - the merchant name;
   - a category tag with its colour dot;
   - the amount, through the `money` filter;
   - an inert edit affordance.

   A refund shows a green `−$15.00` and a "Refund" tag. A repayment row is muted with the tag "Repayment · not counted", shows "—" for the category and has no edit affordance (as in the mockup). The "To review" tag and the note and Edited markers render nothing for now, because their data does not exist yet.
4. The header line reads `N transactions · spend $X`. N is the filtered count. Spend is purchases minus refunds over the filtered set. Repayments are excluded.
5. The month picker reads `‹ Month YYYY ›`.
   - Next is disabled (not a link, `aria-disabled`) on the latest month with data.
   - Previous is disabled on the earliest month.
   - With `month=all` the picker reads "All months" with both arrows disabled.
   - The selected month carries to the nav links for Dashboard and Insights, and to Transactions, as `?month=YYYY-MM`.
6. Empty states.
   - No transactions at all: an empty state with a button to `/import`. The page returns 200, which AT-027 and AT-028 need.
   - Filters match nothing: "No transactions match" with a "Clear filters" link that keeps the month.
7. Phone layout (under 768 px):
   - rows are grouped under day headings such as "SATURDAY 28 NOVEMBER";
   - the table becomes a list of cards with description, category line and amount;
   - search is full width, and the category and type filters show as chips;
   - touch targets are at least 44 px.
8. Display formats.
   - `money` and `date` filters are used everywhere. Zero-decimal currencies show no decimals, and negatives use `−`.
   - Settings changes alter the next render only. Stored `*_minor` values and dates are never written.
9. `transactions` and `transactions-phone` move from `PENDING` to `DELIVERED` in `tests/screens/test_screens.py`. They match the mockups in layout, components and states.
10. Unauthenticated `GET /transactions` redirects 303 to `/login`.
11. `factory/validate all` passes.

## Design

### UI

Mockups: `factory/design/screens/transactions.png` and `transactions-phone.png`. Layout: `factory/design/design.md`, Transactions rows.

Page `templates/transactions/index.html`, extending `frame.html` with `active="transactions"` and `selected_month` set.

Page header:
- Title "Transactions" on the left.
- The month picker macro on the right.

Filter bar (`<form method="get" action="/transactions">`):
- Hidden `month` input, unless it is `all` or omitted.
- Search input, `name="q"`, placeholder "Search descriptions", search icon.
- `<select name="category">` with "All categories" first, then categories in `sort_order`.
- `<select name="type">` with All types, Purchases, Refunds, Repayments.
- A "Search" submit button, visually hidden on desktop but still working without JavaScript.
- The summary text on the right.

`app.js` gets one small `change` handler for `[data-autosubmit]` selects that submits the form. No inline script.

Card containing the table:
- Columns: DATE, DESCRIPTION, CATEGORY, AMOUNT, then an edit column (a pencil icon button, `aria-label="Edit transaction"`, `disabled`/inert until T009).
- Footer with `1–16 of 143` and numbered pagination links with `…` and `›`. Prev and next are links carrying the current filters and the `page` parameter. The current page is `aria-current="page"` in the accent colour.
- Single markup for desktop and phone, in the style of `imports/_file_section.html`. The `<tbody>` and rows switch to a grid under `md`. Phone-only heading rows (`<tr class="md:hidden">` with a `<th colspan>`) come before the first row of each day. Same-day rows on a phone may render as separate cards, since one markup can't merge them. This is an accepted difference.

Row markup (read by the driver):
- `<tr data-testid="tx-row" data-id="{{ id }}" data-kind="purchase|refund|repayment">`.
- Inside it: `<time datetime>`, `data-testid="description"` (mono), `data-testid="merchant"`, `data-testid="category"` (the name only, inside the pill, which also carries the `cat-dot cat-N` span), `data-testid="amount"`.
- `data-testid="edited"` and `data-testid="note"` elements render only when the transaction is edited or has a note (the mockup's "Note: ..." line). They are empty until T009 and T012, but the templates support them now.

Macros:
- `macros/month_picker.html`: `month_picker(label, prev_href, next_href)`.
- Add `category_tag(name, colour_index)` to `macros/tags.html` and reuse it in `imports/_file_section.html`, replacing its inline copy.
- `empty_state` goes in `macros/empty_state.html`.
- The `Refund` and `Repayment · not counted` tags use token classes only. No hex colours, no `style=`.
- Add the icons `search`, `pencil`, `chevron-left`, `chevron-right` and `list` to `macros/icons.html`.

`nav.html`: when `selected_month` is defined, the hrefs for `dashboard`, `transactions` and `insights` get `?month={{ selected_month }}`.

### HTTP

| Route | Method | Notes |
|---|---|---|
| `/transactions` | GET | Query: `month`, `q`, `category`, `type`, `page`. Always 200 with HTML (full page; no HTMX needed). Behind login by the global dependency. No POST, so no CSRF work. |

### Data model

No schema change and no Alembic revision. The existing `ix_transaction_date` and `ix_transaction_category_id_date` indexes serve the queries.

### Service and domain surface

`domain/months.py` (pure):
- `parse_month(text) -> str | None`, which accepts only `YYYY-MM` with month 1 to 12.
- `month_of(d: date) -> str`.
- `month_bounds(month) -> tuple[date, date]`, the first day and the first day of the next month (end exclusive).
- `shift_month(month, delta) -> str`.
- `day_groups(items, key)`, which groups consecutive items by date for the phone headings.

`web/formatting.py` adds a `day_heading(date) -> str` filter ("Saturday 28 November"), using English names from tables rather than the locale. Register it in `templating.py`.

`domain/thresholds.py` adds `TRANSACTIONS_PAGE_SIZE = 50`, with the PRD name in a comment.

`db/repositories/transactions.py` adds, all in SQL:
- `month_range(session) -> tuple[date, date] | None`, from `min` and `max` of `Transaction.date`.
- `list_page(session, filters, limit, offset)`, joined to `Category`.
- `count_and_spend(session, filters)`, where spend is `sum(case purchase +amount, refund -amount, repayment 0)`.

The filters are a frozen dataclass: date range or None, search term, category id, type.

`services/transactions.py` is new.
- `list_transactions(session, *, month, search, category_id, kind, page) -> TransactionList`, a read-only function that never commits.
- Frozen dataclasses: `TransactionRow`, `MonthPicker`, `Pagination`, `TransactionList`.
- `TransactionRow` holds `id`, `date`, `description` (original description as printed), `merchant`, `amount_minor`, `type`, `category_name`, `colour_index`, `note`, `edited`.
- `Pagination` holds `page`, `page_count`, `first`, `last`, `total`, and the numbered window with ellipses.
- `TransactionList` holds `rows`, `month`, `month_options`, the resolved filters, and `has_any_transactions`.
- It returns the category options for the filter and the resolved month.
- Display settings come from `imports.display_settings`, which already exists.

Layering: the route passes only parsed query values and renders. `services/` has no FastAPI imports and `web/` no DB imports.

### Driver contract (`tests/support/site.py`)

`Site.transactions(month=None, *, search=None, category=None) -> list[TxRow]`:
1. Requests `/transactions?month=<month or all>` plus `q` and `category`.
   - A category name is mapped to its id with `select_options(html, "category")` on the page.
2. Follows each `rel="next"` pagination link until there is none, so every page is read.
3. Builds `TxRow`s from `tx-row` elements:
   - `description`, `merchant`, `amount` and `category` through `child_text`;
   - `iso_date` and `date` from `times[0]`;
   - `id` from `attrs["data-id"]`;
   - `kind` from `attrs["data-kind"]`, title-cased;
   - `edited` true when an `edited` child exists;
   - `note` from the `note` child text.

The method's docstring contract is unchanged. Only the `raise pending(...)` body is replaced.

## Approach

Server-rendered read-only page with plain GET filters. This is the simplest thing that satisfies the PRD and works without JavaScript. The page needs no HTMX, since filters are links and a GET form.

Rules and layering:
- The month filter is a date range on the indexed `date` column (`>= first of month`, `< first of next month`). It is not `strftime`, so 31 December, 1 January and 29 February land correctly.
- Aggregates (count, spend) and paging run in SQL with `LIMIT/OFFSET`. Nothing loads whole months into Python.
- The `data-testid` and `<time>` contract from `site.py` is kept. The preview template's contract is untouched.
- `money` and `date` filters already exist from T001 and T005 (`web/formatting.py`). They need no change.
- `settings` display changes work with no caching because each request reads the account row.

`seed_design_dataset()` is already complete (three statements imported through real PDFs, with the later two held back). No change is needed there. The seeded latest month is November 2026, so `/transactions` renders the mockup's month. Rows are fewer than the mockup's 143, and that's expected.

Files:
- Create: `src/spend_tracker/domain/months.py`, `src/spend_tracker/services/transactions.py`, `src/spend_tracker/web/routes/transactions.py`, `src/spend_tracker/web/templates/transactions/index.html`, `src/spend_tracker/web/templates/macros/month_picker.html`, `src/spend_tracker/web/templates/macros/empty_state.html`.
- Modify: `domain/thresholds.py`, `db/repositories/transactions.py`, `web/formatting.py`, `web/templating.py`, `app.py` (include the router), `templates/macros/nav.html`, `templates/macros/tags.html`, `templates/macros/icons.html`, `templates/imports/_file_section.html` (category tag macro), `static/js/app.js` (autosubmit), `tests/support/site.py`, `tests/screens/test_screens.py`, `tests/acceptance/test_f01_login.py` and `test_f02_import.py` (delete skip decorators only).
- Tests (new): `tests/unit/test_months.py`, `tests/unit/test_transactions_service.py`, `tests/integration/test_transactions_routes.py`.
- Update: `tests/unit/test_web_formatting.py` for `day_heading`.

Frontend assets: the Tailwind build scans templates, so no `frontend/` change is expected. Run `factory/validate build` after the template work to confirm that no class is missing.

## Slices

1. Domain helpers: `domain/months.py`, the `TRANSACTIONS_PAGE_SIZE` threshold, the `day_heading` filter, and their unit tests (month ends, 31 Dec, 1 Jan, 29 Feb 2028, 28 Feb 2027, invalid input).
2. Repository queries and `services/transactions.py`, with unit tests against `db_session` (filters combine, paging boundaries at 49, 50, 51 and 100 rows, spend maths with a refund and a repayment, month fallback, range check, escaping `%` and `_`).
3. The route, the app wiring, and the minimal template. Integration tests: login redirect, filters, pagination, month fallback.
4. `Site.transactions` driver. Delete the seven skip decorators and run the acceptance tests green.
5. Template polish to the mockups: month picker macro, filter bar, `category_tag`, tags, muted repayment rows, pagination, empty states, phone day headings and chips, `nav` month carry, and the icons. Change `app.js` for autosubmit.
6. Screens: move `transactions` and `transactions-phone` to `DELIVERED` (`/transactions`, in `NEEDS_HISTORY`). Run `factory/validate screens` and compare with the PNGs.
7. Run `factory/validate lint`, `typecheck`, `build`, `test`, `screens`, then `all`.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-004, AT-005, AT-007, AT-016, AT-027, AT-028, AT-029 | The seven acceptance tests above, run unchanged through `Site.transactions` and real PDF imports. |
| 1 month rules | Unit tests for the service (latest default, in-range empty month, out-of-range and malformed fallback, `month=all`). Unit tests for `domain/months.py` (month ends, 31 Dec to 1 Jan, 29 Feb 2028 in its month, 29 Feb absent from a 2027 range, `shift_month` across the year). An integration test imports statements spanning 16 Dec to 15 Jan and checks that rows split between the two months. |
| 2 filters and paging | Integration tests: search, category and type each alone, all three combined, a case-insensitive search, a literal `%`, an invalid category or type ignored, and pages at 49, 50, 51 and 100 rows (the boundary rows land on the right page, and an oversized `page` clamps). These need 100 or more rows, seeded with a helper that writes a few multi-line Layout C PDFs through `Builders.import_rows`. |
| 3 row content | Integration tests parse the HTML with `tests/support/html.py`: refund shows `−$15.00` plus the Refund tag, a repayment has the muted class text and "Repayment · not counted" and no category pill, the `<time datetime>` value is ISO and the text is in the account format, and the description sits in the mono element. |
| 4 header summary | A service unit test plus an integration assertion that the text "N transactions · spend $X" excludes repayments. |
| 5 month picker | Integration tests for the disabled next and previous states, `month=all` ("All months"), and the nav links carrying `?month=`. |
| 6 empty states | Integration tests: a fresh install shows the import empty state with status 200 (also covered by AT-027 and AT-028). A filter with no match shows "No transactions match" and a Clear filters link that keeps the month. |
| 7 phone layout | `factory/validate screens` renders `transactions-phone.png` at 390 px. A browser test (`@pytest.mark.browser`) at 390 px checks the day heading text and a 44 px minimum height on the filter chips, using `get_by_role` locators. |
| 8 display formats | AT-004, AT-005 and AT-007, plus an integration test that records the stored `amount_minor` and `date` before and after a Settings change and asserts they are equal. |
| 9 screens | `tests/screens/test_screens.py` runs both screens. QA compares the output PNGs with the mockups. |
| 10 auth | An integration test: an unauthenticated `GET /transactions` returns 303 to `/login`. The existing auth-gate test pattern is extended. |
| 11 CSP and style | The existing CSP browser check (no console errors) is run on the transactions page. A repo-hygiene lint confirms there are no inline styles or hex colours. |

Regression: `tests/integration/test_import_browser.py` and `test_browser_frame.py` still pass after the `category_tag` extraction and the `nav` change.

## Risks

- One markup for the table and the phone list: same-day rows can't share one card. Accepted, and noted in the Design section. If QA insists, the fallback is a per-day `<section>` list with the desktop table built from CSS grid.
- The seeded dataset has about 4 rows in November 2026, where the mockup shows 143. Layout checks use the mockup's structure, not its numbers. Pagination and the `…` window are covered only by integration tests with generated data, not by the screens run.
- `month=all` adds a value the PRD does not name. It is only used by the driver and nothing links to it. The criterion for omitted month (latest month with data) remains the browser behaviour.
- The 100-row pagination tests need statements with many lines. If the generated Layout C PDFs are slow, build them as a few statements of about 30 lines each.
- `PENDING_FORMAT` and `PENDING_PASSWORDS` stay defined in `test_f01_login.py`. `PENDING_PASSWORDS` becomes unused. This is harmless, and Build must not edit test assertions to remove it.
- T009 and T012 will replace the inert edit button and fill the `edited` and `note` slots. Their markup must not be renamed, or the driver breaks.

## Decisions

All recorded in the decision log with `factory-state decision add`:

- `month` omitted shows the latest month with data in the browser. `month=all` means every month and is used by the driver — the task says both.
- A month is unknown (and falls back to the latest) when malformed or outside the first-to-last month with data. An in-range empty month shows the empty state.
- Search matches description and merchant name, case-insensitive, with LIKE wildcards escaped.
- The phone "To review" chip is omitted until flags exist. Phone filters are the category and type selects styled as chips.
- Row driver data uses `data-id` and `data-kind` attributes. The `edited` and `note` elements are testid'd and present only when relevant. Purchases carry no tag.
- The selected month is carried to the nav through a `selected_month` template variable. Only Transactions sets it for now.
- The page size is 50 (`TRANSACTIONS_PAGE_SIZE`). Out-of-range pages clamp. The previous arrow is disabled at the earliest month.
