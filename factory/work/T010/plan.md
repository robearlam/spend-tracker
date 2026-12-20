# Task Plan — T010: Monthly dashboard

Task: T010
Run: RUN-2026-12-21-T010-PLAN
Date: 2026-12-21

## Goal

A logged-in user opens `/dashboard` and sees one calendar month of spending, by default the latest month with data. The page shows the total, the change against the previous month and against the 12-month average, spend by category (doughnut and table), 12 months of stacked bars, the top 10 merchants and the month's transactions, which can be searched and filtered by category. Spend is purchases minus refunds, grouped by the effective transaction date. Repayments never count. Amounts and dates use the account's currency and date format. The page works at desktop and phone width and has the designed empty states.

## Acceptance Criteria

PRD acceptance tests turned on (only the `@pytest.mark.skip` decorator is deleted, and `enabled = true` is set in `factory/backlog/acceptance.toml`):
- **AT-003** `tests/acceptance/test_f01_login.py::test_f01_gbp_amounts_are_shown_with_pound_sign`: `£54.20` shows on `/dashboard?month=2026-11` and on `/transactions?month=2026-11`.
- **AT-019** `tests/acceptance/test_f02_import.py::test_f02_layout_a_example`: the November 2026 dashboard total is `$93.35` and October's is `$84.25`.
- **AT-044** `tests/acceptance/test_f06_dashboard.py::test_f06_january_2024_totals_by_calendar_month`: January 2024 total `$56.19`; Groceries `$54.20`, Subscriptions `$16.99`, Shopping `−$15.00`; WOOLWORTHS is the first top merchant; December 2023 total `$80.00`.

Refined criteria:
1. **Month.** `GET /dashboard` shows the latest month with data. `?month=YYYY-MM` shows that month when it lies between the first and last data months. A missing, malformed, out-of-range or `all` value falls back to the latest month. The shared month picker shows `‹ November 2026 ›`. Previous is disabled on the first data month and next on the latest. The arrows link to `/dashboard?month=…`. The nav carries `?month=` to Transactions and Insights through `selected_month`.
2. **Spend rule.** For the selected month, spend = sum(purchase `amount_minor`) − sum(refund `amount_minor`) over the effective `date`, `type` and `category_id` columns. Repayments are excluded everywhere except the transactions card, where they are listed but muted and tagged "Repayment · not counted".
3. **Stat cards** (4 in a row on desktop):
   - *Total spend*: `--text-3xl` amount and "N purchases and refunds".
   - *vs <previous month label>*: signed change (`+$232.45` or `−$40.00`), a chip with ▲ amber or ▼ green and the percent to one decimal, and "from <previous total>". If the previous month is before the first data month, the card shows `—` and "No earlier months". The chip is hidden when the baseline is ≤ 0 or the change is 0.
   - *vs 12-month average*: same layout with "average <amount>". The window is the months from max(first data month, selected − 12) to selected − 1. Gap months count in the divisor. The result is rounded half away from zero in minor units. An empty window shows `—` and "No earlier months".
   - *Transactions* (M1 slot for Budgets): the count of all the month's transactions and "including N repayment(s)".
4. **Spend by category** card (7/12 width), with the head "Spend by category" and the month label:
   - The table lists every category with at least one purchase or refund in the month, ordered by spend descending, then by category `sort_order`. Columns are Category (colour dot), Spend and Share. Share is one decimal and is shown only when both the category spend and the total are positive, otherwise `—`. Negative totals show with a real minus sign.
   - The doughnut takes the positive categories only, coloured by `colour_index`. Its centre shows the total and "N categories" (N = doughnut slices).
   - The table is the chart's text equivalent. A muted skeleton shows until the chart is drawn.
   - When the month has no purchases or refunds, the card shows "No spending in this month" instead of the chart and table.
   - On phones the table becomes a list ordered by share and spend. Rows after the 5th are hidden behind a "Show all N categories" button.
5. **Top merchants** card (5/12): up to 10 effective merchant names with positive month spend, ranked by spend descending and then by name. Each row shows the rank, the name, the count `N×` (purchases plus refunds), the amount and a bar whose width is the percent of the first merchant's spend (set by `app.js` from `data-percent`). The card shows "No spending in this month" when empty. Phone: no bars or counts, the top 5 shown, and a "Show top 10" button.
6. **Spend over time** card (full width): stacked bars for the 12 months ending at the selected month, labelled with short month names (`Dec … Nov`). The selected month is outlined. The series are the top 5 categories by positive 12-month spend plus "All other categories" (the `--chart-13` grey). Negative month-category values are clamped to 0. The legend shows those 6 series. A visually hidden table (month × series) is the text equivalent. When all 12 months are zero the card shows "No spending in this month".
7. **Transactions** card (full width):
   - The card holds a search box ("Search descriptions") and a category select ("All categories" and the categories in sort order).
   - It shows the first 8 matching rows of the month, newest first: date (`<time datetime>` in the account format), mono description with Refund or Repayment tags, category tag and amount (refunds green with `−`).
   - The footer reads "Showing X of Y" and has a "View all transactions →" link to `/transactions?month=…` that keeps `q` and `category`.
   - Phones show 4 rows as cards. The filters affect only this card. With JavaScript the form swaps the `_transactions.html` partial through HTMX and pushes the URL. Without it, the GET reloads the page.
   - "No transactions match" shows when filters exclude everything.
8. **States:**
   - No transactions at all: the existing empty card (`dashboard-empty.png`) plus the four dashed placeholder stat slots, and no month picker.
   - A month in range with no transactions: the stat cards show `$0.00`, and the charts and merchants show "No spending in this month".
9. **M2 slots:** template comments mark where the review callout (above the stats), the Budgets stat and its column, and the top-3 recommendations go. None of them render.
10. **Responsive:** ≥1024 px matches `dashboard.png`. Between 768 and 1023 px the two-column grid becomes one column. Below 768 px the layout matches `dashboard-phone.png`: single column, the total card holds both change figures under a divider, and the order is picker, total, category, spend over time, merchants, transactions.
11. **CSP:** the dashboard HTML has no `style=` attribute and no `<script>` without `src`. A browser test shows no console errors and both charts drawn (`data-chart-ready`).
12. **Performance:** with about 20,000 transactions over 10 years, a warm `GET /dashboard` responds in under 1 s.
13. **Driver:** `Site.dashboard(month)` returns `Dashboard(text, total, by_category, top_merchants)` read from `data-testid` elements.
14. **Screens:** `dashboard` and `dashboard-phone` move from `PENDING` to `DELIVERED` in `tests/screens/test_screens.py`. `dashboard-empty` stays delivered.
15. `factory/validate all` passes.

## Design

### UI

Template `templates/dashboard/index.html` extends `frame.html` and sets `active="dashboard"` and `selected_month`. Use only token-backed classes (`bg-ui-surface`, `text-ui-muted`, `border-ui-border`, `bg-ui-warning-soft text-ui-warning`, `bg-ui-positive-soft text-ui-positive`, `.cat-N`, `.cat-dot`) and the existing macros (`month_picker`, `category_tag`, `refund_tag`, `repayment_tag`, `empty_state`, `icon`).

Layout (desktop, inside the 1200 px content column, gaps 24 px):
```
[h1 Dashboard ........................................ month_picker]
{# M2: review callout slot #}
[stat Total][stat vs Oct][stat vs 12-mo avg][stat Transactions {# M2: Budgets #}]
[card Spend by category  lg:col-span-7 ][card Top merchants lg:col-span-5]
[card Spend over time (full)]
[card Transactions (full)  id="dashboard-transactions"]
{# M2: top-3 recommendations slot #}
```
New templates and macros:
- `dashboard/index.html`: the page. It has two branches: `report.has_any_transactions` false renders the empty state.
- `dashboard/_empty.html`: the existing empty card plus 4 dashed placeholder boxes (`border border-dashed border-ui-border rounded-lg h-27`, hidden on phones).
- `dashboard/_transactions.html`: the transactions card, the HTMX partial.
- `macros/stat_card.html`: `delta_stat(label, change, currency)` and the total card. This avoids copying class strings. It is a new file, so `tags.html:stat_card` (import pages) stays untouched.

`data-testid` contract (read by the driver):
- `total` on the Total spend amount only. The doughnut centre does not carry it.
- `category-row` on each table row, with nested `category-name` (the name only) and `category-spend` (the amount).
- `merchant-row` on each merchant row, with nested `merchant-name` (the name only; the `N×` count sits outside it) and `merchant-spend`.
- `dashboard-tx-row` on transaction card rows. This is deliberately not `tx-row`, so the driver's transactions parsers never see them.

Every item renders once in the DOM. Phone/desktop differences are CSS only (`max-md:` / `md:`), so the driver never sees duplicates.

Charts (CSP-safe):
- `<div data-chart='{{ chart | tojson }}' class="relative …skeleton">` containing a `<canvas aria-hidden="true">`.
- The doughnut centre is an absolutely positioned HTML overlay holding the total and "N categories".
- `static/js/charts.js`, loaded with `defer` after `vendor/chart.umd.min.js` through a new `{% block scripts %}` in `base.html`, reads the JSON and creates the Chart.
- It reads colours with `getComputedStyle(document.documentElement).getPropertyValue("--chart-" + index)`. The outline of the selected month uses `--color-text`, and grid lines `--color-border`.
- `animation: false`, `responsive: true`, `maintainAspectRatio: false`. The legend is HTML rendered by the template, not by Chart.js.
- Tooltips use the server-formatted strings. Axis ticks are compact (`$4k`) from `symbol` and the value / 100.
- When drawn, it removes the skeleton class and sets `data-chart-ready` on the container.
- It redraws on `prefers-color-scheme` change, reading the new colours.

Doughnut JSON: `{"kind": "doughnut", "values": [minor…], "colours": [index…], "labels": [name…], "formatted": ["$842.30"…]}`.
Bar JSON: `{"kind": "bar", "months": ["Dec"…], "selected": 11, "symbol": "$", "series": [{"label": "Groceries", "colour": 1, "values": [minor…], "formatted": [...]}…]}`.

`app.js` additions:
- `[data-percent]`: sets `element.style.width = n + "%"` (CSSOM is allowed) on load and after `htmx:afterSettle`.
- `[data-expand-toggle]`: a button that toggles `data-expanded` on its closest `[data-expandable]` card and flips `aria-expanded` and its label ("Show all 10 categories" ↔ "Show fewer", "Show top 10" ↔ "Show top 5"). Rows with index > 5 carry `max-md:hidden max-md:group-data-expanded:table-row` (or `:flex` for lists), and the card has `group`.

Phone details follow `dashboard-phone.png`:
- The picker is full width under the title.
- The total card has a divider and then the two change figures side by side. The separate change cards are `max-md:hidden`, and the total card's inline pair is `md:hidden`. Each value renders twice, but neither copy carries a testid, so the driver contract is not affected.
- Category rows are `name … share … spend` with the spend bold.
- Merchant rows have no bars or counts.
- Transaction rows are mono description, then `date · dot category · Refund`, with the amount on the right.
- Touch targets are ≥ 44 px.

### HTTP routes and forms

- `GET /dashboard?month=YYYY-MM&q=<text>&category=<id>` (behind the auth gate, read-only, no CSRF needed).
  - Full page normally.
  - When `HX-Request: true` and `HX-Target: dashboard-transactions`, it returns only `dashboard/_transactions.html`.
  - Unknown `category` ids are ignored, as on Transactions.
- The filter form uses `method="get" action="/dashboard"` with a hidden `month`. For HTMX it has `hx-get="/dashboard" hx-target="#dashboard-transactions" hx-swap="outerHTML" hx-push-url="true" hx-trigger="input changed delay:300ms from:input[name=q], change from:select[name=category], submit"`. It does not use `hx-select`, because the route returns the fragment itself. It also has a visually hidden Search submit button for no-JS. The form sits in the card head, outside `#dashboard-transactions`. The swapped element wraps only the rows, the empty message and the footer, so the search box keeps focus while typing. `_transactions.html` is that wrapper.
- `GET /` keeps redirecting to `/dashboard`. No new POST routes.

### Data model

No schema change and no Alembic revision. The queries use the existing indexes `ix_transaction_date` and `ix_transaction_category_id_date` (ADR-004) through `date >= first AND date < after` range predicates. There is no `strftime` in WHERE clauses; it appears only in SELECT and GROUP BY.

## Approach

Layers follow ADR-002: the route calls one service, the service composes repository aggregates and pure domain helpers and returns frozen dataclasses, and the template renders them.

1. **`domain/months.py`**:
   - Add `clamp_month(requested: str | None, first: date, last: date) -> str`: the parsed month if it lies within `[month_of(first), month_of(last)]`, else the latest month.
   - Add `months_between(start: str, end: str) -> list[str]` (inclusive; empty when start > end).
   - Add `short_month_name(month) -> str` ("Nov").
   - `services/transactions._resolve_month` keeps its `all` check and then calls `clamp_month`. Its behaviour is unchanged; T006 tests prove it.
2. **`domain/reports.py`** (new, pure):
   - `divide_rounded(total: int, count: int) -> int`: half away from zero.
   - `percent_tenths(part: int, whole: int) -> int | None`: None when `whole <= 0`, half away from zero.
   - `average_window(selected: str, first_month: str) -> list[str]`.
   - `top_series(totals_by_category: dict[int, int], limit=5) -> list[int]`.
   - `clamp_positive(value) -> int`.
3. **`domain/thresholds.py`**: add `TOP_MERCHANTS = 10` (PRD F6), `SPEND_OVER_TIME_MONTHS = 12` (PRD F6), `AVERAGE_MONTHS = 12` (PRD F6 "12-month average"), `CHART_TOP_CATEGORIES = 5` (design standard legend), `DASHBOARD_TRANSACTIONS_SHOWN = 8` (assumed), `PHONE_LIST_SHOWN = 5` (design).
4. **`db/repositories/reports.py`** (new). A shared `_spend` CASE expression gives purchase +amount and refund −amount, and the queries filter `type IN (purchase, refund)`.
   - `spend_by_month_and_category(session, first: date, after: date) -> list[tuple[str, int, int, int]]`: `(YYYY-MM, category_id, spend, count)`, grouped by `strftime('%Y-%m', date)` and `category_id`. One query covers selected − 12 to selected, so the average, previous month, category table and bars all come from it.
   - `top_merchants(session, first, after, limit) -> list[tuple[str, int, int]]`: grouped by `merchant`, `HAVING spend > 0`, ordered by spend desc and merchant asc, limited.
   - `month_counts(session, first, after) -> tuple[int, int]`: all transactions and repayments in the month.
   - The month's transaction rows reuse `repositories.transactions.list_page` and `count_and_spend` with `TransactionFilters` (T006 code), with limit `DASHBOARD_TRANSACTIONS_SHOWN`, offset 0. `month_range` is reused for the first and last dates.
5. **`services/reports.py`** (new): `monthly_dashboard(session, *, month: str | None, search: str, category_id: int | None) -> MonthlyDashboard`. It makes no commit.
   - Dataclasses: `MonthlyDashboard`, `Change(amount_minor, baseline_minor, percent_tenths | None)` (None for the card means no earlier months), `CategorySpend(id, name, colour_index, spend_minor, share_tenths | None)`, `MerchantSpend(name, spend_minor, count, bar_percent)`, `SpendSeries(label, colour_index, values_minor: list[int])`, and `SpendOverTime(months: list[str], selected_index, series)`.
   - The transactions card holds the rows (reusing `services.transactions.TransactionRow`), `shown`, `total_count`, `search`, `category_id` and `categories` (`CategoryOption` list).
   - It also carries `picker: MonthPicker` (reused from `services.transactions`), `month`, `has_any_transactions`, `purchase_refund_count`, `transaction_count` and `repayment_count`.
   - Category names, colour indexes and sort order come from one `select(Category…)`.
   - The 12-month series totals use positive values. The top 5 by total keep their own series, and the rest are summed into "All other categories" with colour 13.
   - Logging is limited to `logger.debug("Dashboard built: %d categories", n)`: counts only.
6. **`web/formatting.py`**: add the `percent(tenths: int) -> str` filter (`247` → `24.7%`) and register it in `templating.py`.
7. **`web/charts.py`** (new, presentation only): `doughnut_data(report, currency) -> dict[str, object]` and `bars_data(report, currency) -> dict[str, object]`. They format the tooltip strings with `formatting.money` and the month names with `short_month_name`.
8. **`web/routes/dashboard.py`**: parse `month`, `q` and `category` (reusing the `_number` pattern), call `reports.monthly_dashboard`, read `imports.display_settings` for currency and date format, and render the full page or the partial. Pass `selected_month=report.month or ""`.
9. **Templates and JS** as in Design. `base.html` gains `{% block scripts %}{% endblock %}` after `app.js`, and the dashboard fills it with the two `<script src defer>` tags. `charts.js` is a new hand-written file. Chart.js is already vendored by `build_assets.py`, so no dependency changes.
10. **Driver `tests/support/site.py`**: implement `dashboard()`. It does a GET of `/dashboard` (with `params={"month": month}` when given), asserts status 200 and parses with `elements_with_testid`:
    - `total`: the text of the first `total`.
    - `by_category`: `{child_text("category-name"): child_text("category-spend")}`.
    - `top_merchants`: a list of `child_text("merchant-name")`.
    - `text`: `visible_text`.
    - Update the docstring to say T010 owns it.

This is the simplest sound route. There are two cheap aggregate queries plus T006's page query, no new tables and no new dependencies, and the PRD rule lives in one SQL CASE and the pure domain helpers.

## Slices

1. **Domain:** `clamp_month`, `months_between` and `short_month_name` in `months.py` (switch `services/transactions._resolve_month` to `clamp_month`), the new `domain/reports.py`, and the thresholds. Unit tests first.
2. **Repository and service:** `db/repositories/reports.py` and `services/reports.py` with dataclasses. Unit tests with `db_session` covering every edge case in the Test Plan.
3. **Route and static markup:** the route, `formatting.percent`, `dashboard/index.html`, `_empty.html`, `_transactions.html` and `macros/stat_card.html` with the testid contract. Implement `Site.dashboard`. Delete the skip on AT-044, AT-019 and AT-003, flip `acceptance.toml`, and add the integration route tests.
4. **Charts:** `web/charts.py`, `static/js/charts.js`, the `base.html` scripts block, the `data-percent` and expand toggles in `app.js`, the skeletons and the visually hidden tables. Add the browser test.
5. **Responsive polish and screens:** the phone layout per `dashboard-phone.png`, the 768–1023 px single column and the M2 slot comments. Move `dashboard` and `dashboard-phone` to `DELIVERED` (path `/dashboard`, in `NEEDS_HISTORY`). The screen test waits for `[data-chart-ready]` before the screenshot when the name starts with `dashboard` and is not `dashboard-empty`. Compare the output in `factory/screens/` with the mockups.
6. **Performance:** add the integration test with about 20,000 rows. Check its query plan if it is slow (the indexes are already present). Then run `factory/validate all`.

## Test Plan

| Criterion | Tests |
|---|---|
| AT-003, AT-019, AT-044 | The existing acceptance tests with only the skip removed: `test_f01_gbp_amounts_are_shown_with_pound_sign`, `test_f02_layout_a_example`, `test_f06_january_2024_totals_by_calendar_month`. |
| 1 Month | `tests/unit/test_months.py` (extend): `clamp_month` for in range, before first, after last, malformed, None; `months_between` across a year end; `short_month_name`. `tests/integration/test_dashboard_routes.py`: default is the latest month; unknown and `all` fall back; picker arrows disabled at the ends and linked to `/dashboard?month=`; nav links carry the month. The existing T006 picker tests still pass. |
| 2 Spend rule | `tests/unit/test_reports_service.py`, parametrised: month boundaries (rows on 31 January and 1 February land in their own months; 29 February 2024 counts in February; 1 March starts March); a purchase and a refund in one category net out; a category whose refunds exceed its purchases totals negative; repayments are excluded from the total, categories and merchants; a statement spanning 16 Dec to 15 Jan splits between the two months; edited effective date and amount are used rather than originals. |
| 3 Stat cards | `tests/unit/test_reports_domain.py`: `divide_rounded` (half away from zero, negatives), `percent_tenths` (zero or negative baseline gives None, rounding), `average_window` (fewer than 12 months of data, exactly 12, more than 12 capped, selected = first month gives an empty window, gap months counted). Service tests: 12-month average with 3 months of data, previous month before the data start gives "no earlier months", previous total zero gives no percent. Route test: chip text and arrows (`▲ 7.3%` amber class, `▼` green class), `—` and "No earlier months". |
| 4 Category | Service: ordering, share tenths, negative share is None, doughnut excludes negatives, centre count. Route: rows carry `category-row` and the real minus sign; "No spending in this month" for an empty month in range; the "Show all N categories" button is present when there are more than 5. |
| 5 Merchants | Service: grouped by effective merchant, refunds netted, zero or negative merchants excluded, ties by name, limit 10, `bar_percent` relative to the first. Route: `data-percent` attributes and the `N×` count outside `merchant-name`. |
| 6 Spend over time | Service: always 12 months ending at the selected month, with empty months before the data start; top 5 plus "All other categories" summed; negatives clamped to 0. Unit test of `web/charts.py` JSON shape (`tests/unit/test_charts_data.py`): formatted strings in the account currency, `selected == 11`. |
| 7 Transactions card | Route: at most 8 `dashboard-tx-row`; "Showing 8 of N" counts repayments; repayment row tagged and muted; refund `−` and green; `q` and `category` filter only the card (category table unchanged); with `HX-Request` and `HX-Target: dashboard-transactions` the response is only the fragment (no `<html>`); "View all transactions" href keeps month, q and category; "No transactions match". |
| 8 States | Route: a fresh account after login shows "No spending to show yet", the placeholders and no `month-picker`; a month in range with no rows shows `$0.00` and "No spending in this month". |
| 9 M2 slots | Route: no "need review" text and no "Budgets" label on the page. |
| 10 Responsive | Browser test `tests/integration/test_dashboard_browser.py` at 390 px: the 6th category row is hidden, "Show all" reveals it and sets `aria-expanded="true"`; the same for "Show top 10". Visual check with the `dashboard`, `dashboard-phone` and `dashboard-empty` screens. |
| 11 CSP | Route test: the dashboard HTML (with data and empty) has no `style=` and every `<script` has `src=`. Browser test: no `console` errors while loading the dashboard with data, both `[data-chart]` reach `data-chart-ready`, and a merchant bar has a non-zero width. |
| 12 Performance | `tests/integration/test_dashboard_performance.py`: `site.start()` and one `builders.import_rows` (batch and categories), then a bulk `insert(Transaction)` of 20,000 rows over 2016-12 to 2026-11 (mixed types and categories, fictional `EXAMPLE` merchants) through `app.state.session_factory`. One warm-up GET, then `time.perf_counter()` around `GET /dashboard`, asserting < 1.0 s and status 200. |
| 13 Driver | Exercised by AT-044, AT-019 and AT-003. |
| 14 Screens | `factory/validate screens` renders `dashboard`, `dashboard-phone` and `dashboard-empty`. |
| Auth | Route test: logged-out `GET /dashboard` redirects to `/login` (also AT-001). No POST routes are added, so there is no CSRF case. |

## Risks

- **Driver duplicates:** if phone and desktop markup is duplicated, `by_category` and `top_merchants` would double up or misread. This is mitigated by the render-once rule and by testids only on the single canonical element. The duplicated phone change figures carry no testid.
- **SQLite `strftime` on DATE columns:** SQLAlchemy stores `Date` as ISO text, so `%Y-%m` works (already used by `spend_by_month_for_batch`). Keep the range predicates on the raw column so the indexes are used.
- **Chart.js under CSP:** Chart.js sets canvas styles through the CSSOM, which is allowed. It must not inject a `<style>` element. Chart.js 4 does not, but the browser test's console check guards it.
- **Screens and chart timing:** screenshots could catch skeletons. The screen test waits for `data-chart-ready`.
- **Performance test flakiness on slow CI:** the 1 s budget comes from the PRD. The queries touch about 13 months (about 2,200 rows) plus a top-merchant group, so there is a wide margin. Bulk insert time is excluded from the measurement.
- **AT-019 depends on the earlier import path.** If it fails for a reason outside the dashboard (preview rows), stop and report rather than edit the test.
- **Mockup review callout and Budgets:** deliberately absent (M2). QA should compare the rest of the layout only.

## Decisions

All are recorded with `factory-state decision add --task T010 --stage Plan`.

1. Month resolution is shared with Transactions through `domain/months.clamp_month`: an unknown, out-of-range or `all` month shows the latest month. This gives one rule for the shared picker.
2. 12-month average window: from max(first data month, selected − 12) to selected − 1, gap months counted, half-away-from-zero integer rounding. An empty window shows `—` "No earlier months". This follows intake ambiguity 10 and keeps money free of floats.
3. Change chips: `—` when the previous month is before the data start; the percent chip (one decimal, per mockup) only when the baseline is > 0 and the change is ≠ 0; ▲ amber and ▼ green. The PRD is silent on missing or zero baselines.
4. The category table lists every category with purchases or refunds, ordered by spend desc then sort order. Share is shown only when both values are positive. The doughnut takes positive categories only. This keeps negative totals visible, as the PRD example needs.
5. Top merchants: effective merchant name, purchases minus refunds, count = purchases + refunds, positive spend only, ties by name, bars relative to the first. The PRD says only "top 10 by spend".
6. Spend over time: always the 12 months ending at the selected month, top 5 categories plus "All other categories" (`--chart-13`), negatives clamped to 0. This matches the mockup legend and the design standard.
7. Transactions card: the first 8 rows (4 on phones), repayments listed and muted, filters only on this card via an HTMX partial with push-url (plain GET without JS), read-only rows, and "View all" keeping the filters. The mockup has no edit column.
8. The M1 fourth stat card shows the Transactions count "including N repayments", as the design standard says for the pre-M2 Budgets slot.
9. Chart data comes from a `data-chart` JSON built in `web/charts.py` with server-formatted tooltips. `charts.js` runs without animation, draws an HTML centre overlay and sets `data-chart-ready`. Scripts load only on the dashboard through a new `base.html` block. This is CSP-safe, uses one money formatter and has testable readiness.
10. The phone "Show all" and "Show top 10" toggles are `app.js` buttons with `aria-expanded`. Without JS the phone shows the top 5. Inline scripts are banned, and desktop shows every row.
11. The performance test bulk-inserts about 20,000 ORM rows through `app.state.session_factory` and times a warm GET. Importing through PDFs would be too slow, and the ORM-row ban applies to acceptance tests only.
12. Percentages are integer tenths from `domain/reports.percent_tenths`, shown by a new `percent` filter. The design standard names a `percent` filter, and this avoids floats.
