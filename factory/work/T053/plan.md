# Task Plan — T053: Report top merchants, what changed and biggest purchases

Task: T053
Run: RUN-2026-12-28-T053-PLAN
Date: 2026-12-28

<!-- Headings marked "required" must appear exactly as written; the verifier checks them. -->

## Goal <!-- required -->

On Reporting the user sees, for the chosen timeframe and category, which merchants took the most money (and each one's transactions), which merchants' spend rose or fell since the timeframe before, and the largest single purchases. A `See all transactions` link opens the same selection on Transactions. All time still loads in under 1 second.

## Acceptance Criteria <!-- required -->

All on `GET /reporting`, following its `timeframe` and `category`. Spend is purchases minus refunds; repayments and hidden rows never count.

1. **Top merchants**: up to `TOP_MERCHANTS` (10) merchants with positive spend, largest first, ties by name. Each shows rank, name, spend and `N transactions` (`1 transaction`). The count is purchases plus refunds.
2. Each merchant is a `<details>` that is closed and holds no transactions until asked for. Opening it loads them by HTMX (`hx-trigger="toggle once"`, `HX-Target: report-merchant-<rank>`), and the answer is only the fragment. Without JavaScript the link in the panel, `/reporting?<timeframe>[&category=]&open=<rank>`, renders the whole page with that merchant open.
3. The transaction list holds that merchant's purchases and refunds in the timeframe and category, newest date then newest id first, `TRANSACTIONS_PAGE_SIZE` per page (`&page=N`, clamped). No address contains a merchant name. An unusable `open` value opens nothing.
4. **What changed** (heading `What changed`): up to 5 merchants whose spend rose and up to 5 whose spend fell against the comparison period, largest change first, over merchants of either period. Each shows name, previous spend, current spend and change. `New` appears when the previous spend is 0 or less. The section and heading are absent with no comparison (including All time), or when neither period has spending. An empty half says `Nothing rose` or `Nothing fell`.
5. **Biggest purchases**: up to 10 purchases (never refunds or repayments), by amount, then newest date, then newest id. Each shows date, description as printed, category and amount.
6. Top merchants and Biggest purchases are absent, heading too, when empty. The T052 empty-timeframe message and breakdown behaviour are unchanged.
7. `see-all-transactions` is an `<a>` to `/transactions` with the timeframe's parameters and `category` when chosen. It is shown whenever any transaction exists.
8. All time with about 20,000 transactions answers in under 1 second, with all categories and with one chosen.
9. The page works at 1440 and 390 px, light and dark, with no inline script or `style=`.

Acceptance tests turned on (delete only the `skip` decorator, in `tests/acceptance/test_f12_reporting_reports.py`):

| ID | Test |
|---|---|
| AT-177 | `test_f12_what_changed_lists_the_merchants_that_rose` |
| AT-178 | `test_f12_what_changed_is_hidden_with_nothing_to_compare` |
| AT-179 | `test_f12_biggest_purchases_start_with_the_largest` |
| AT-180 | `test_f12_a_top_merchant_opens_to_its_transactions` |
| AT-181 | `test_f12_pressing_a_top_merchant_lists_its_transactions` (browser) |
| AT-182 | `test_f12_see_all_transactions_keeps_the_timeframe_and_category` |

The `Site` driver methods these need already exist in `tests/support/site.py`. Do not change them.

## Design <!-- required -->

### Routes (no new route, no migration, no dependency)

`GET /reporting` gains `open: str` and `page: str` query parameters, parsed with the existing `_number`.

- If `HX-Request: true` and `open` is a number and `HX-Target == "report-merchant-<open>"`: return `reporting/_merchant.html` only. If the rank no longer exists, the fragment says `This list has changed. Reload the page.`
- Otherwise: the full page, with that merchant open when the rank exists.

`Links` (in `web/routes/reporting.py`) gains two methods, both keeping the category:

- `merchant(timeframe, rank, page=1)`: `/reporting?<timeframe>&category=..&open=<rank>`, with `&page=N` only when `page > 1`.
- `see_all(timeframe)`: `/transactions?<timeframe>&category=..`. All time is already `month=all`.

### Data (plain frozen dataclasses in `services/reporting.py`)

- `MerchantTotal(name, spend_minor, count, bar_percent)`: `bar_percent` is relative to the first merchant, via `divide_rounded`.
- `MerchantTransaction(date, description, amount_minor, is_refund)`: `amount_minor` is signed, negative for a refund.
- `MerchantPanel(rank, rows, pagination)`, with `pagination: Pagination` from `services/paging.py`.
- `Purchase(date, description, category_name, colour_index, amount_minor)`.
- `Movers(risen, fallen)`, holding `domain.reports.Mover(name, before_minor, now_minor, change_minor, is_new)`.
- `SpendReport` gains `top_merchants`, `opened: MerchantPanel | None`, `movers: Movers | None` and `biggest`. The empty (no transactions) report gets empty lists and `None`.

### UI

Section order in `reporting/index.html`, after the chart:

1. A `grid gap-4 md:gap-6 lg:grid-cols-12`: Breakdown (`lg:col-span-7`) and Top merchants (`lg:col-span-5`). If one is absent, the other spans 12. Between `lg` and `xl` the Breakdown's doughnut stacks above its table (`lg:max-xl:flex-col lg:max-xl:items-center`, table `lg:max-xl:self-stretch`).
2. What changed, full width.
3. Biggest purchases, full width.
4. `See all transactions →`, a ghost accent link, 44 px high on phones.

Cards use the same panel classes and `h2` style as `_breakdown.html`, each with `aria-labelledby`.

**Top merchants** (`reporting/_top_merchants.html`; look of the Dashboard's card):

- `<ol>`; each `<li data-testid="report-merchant-row">` holds `<details class="group/merchant">`.
- The `<summary>` (at least 44 px high, pointer, visible focus ring) holds: rank; name (`report-merchant-name`, `wrap-anywhere`); spend (`report-merchant-spend`, right); count (`report-merchant-count`, the words `4 transactions`); the bar (`data-percent`, `aria-hidden`); a chevron that rotates when open. All ten rows are shown on phones.
- Under the summary: `<div id="report-merchant-{rank}">`.
- A closed row has, on the `<details>`: `hx-get="{{ links.merchant(params, rank) }}"`, `hx-trigger="toggle once"`, `hx-target="#report-merchant-{rank}"`, `hx-swap="innerHTML"`. Its panel holds `<a href=same>Show transactions</a>`.
- A server-opened row has `<details open>`, with `hx-target` and `hx-swap` but no `hx-get` or `hx-trigger`, and includes `_merchant.html` in the panel.
- The panel div has `hx-boost="true" hx-push-url="false"`, so page links swap inside the panel. It inherits target and swap from the `<details>`.

**`reporting/_merchant.html`**: a `<ul>` of `<li data-testid="report-transaction-row">`, each with `<time datetime="YYYY-MM-DD">` (text through `date(date_format)`), `description` (mono, wraps, `refund_tag()` for refunds) and `amount` (`money`; refunds in `text-ui-positive`). Below it, `page_nav(panel.pagination, href)` from `macros/pagination.html`, only when `page_count > 1`. It is used both as an include and alone, so it takes everything from context: `panel`, `links`, `timeframe`, `currency`, `date_format`.

**What changed** (`reporting/_what_changed.html`):

- Card head: `What changed`, with muted `from <comparison.label(date_format)>`.
- Two halves, `Spending up` and `Spending down` (`h3`), side by side from `lg`, stacked below. Each is a `<ul>`.
- Rows are `mover-up-row` or `mover-down-row`. Each holds `mover-name`; a `mover-new` pill reading exactly `New` (only when new, and outside `mover-name`); `mover-before` and `mover-now` with an arrow between them (arrow `aria-hidden`, plus `sr-only` text "to"); and `mover-change` reading `up $120.00` or `down $60.00`.
- Up is amber with `▲`, down is green with `▼`. The glyph is `aria-hidden` and outside `mover-change`.

**Biggest purchases** (`reporting/_biggest.html`): a table (Date, Description, Category, Amount) with an `sr-only` caption; a stacked list on phones, like `_breakdown.html`. Each `<tr data-testid="biggest-row">` holds `<time datetime>`, `description` (mono), `category_tag(...)` (it already emits `data-testid="category"`) and `amount`.

Update the two template comments that say these reports arrive in T053.

## Approach <!-- required -->

Aggregate in SQL, rank in pure domain code, return dataclasses from the service, render partials. This follows ADR-014 and extends the T052 code.

**`domain/thresholds.py`**: add `REPORT_MOVERS_SHOWN = 5` and `BIGGEST_PURCHASES_SHOWN = 10`. Reuse `TOP_MERCHANTS` and `TRANSACTIONS_PAGE_SIZE`.

**`domain/reports.py`**: `Mover` and `movers(now: dict[str, int], before: dict[str, int], limit: int) -> tuple[list[Mover], list[Mover]]`. It takes the union of keys, with a missing key as 0. `change = now - before`; zero is skipped. Risen sort by `(-change, name)`, fallen by `(change, name)`; each is cut to `limit`. `is_new = before <= 0`.

**`db/repositories/reports.py`** (all `VISIBLE`, range on `Transaction.date`, optional `category_id`):

- `top_merchants(session, first, after, limit, category_id: int | None = None)`: add the category condition; the Dashboard's call is unchanged.
- `spend_by_merchant(session, first, after, category_id) -> dict[str, int]`.
- `biggest_purchases(session, first, after, category_id, limit)`: `type == PURCHASE` only; order `amount_minor DESC, date DESC, id DESC`; returns date, original description, category id, amount.
- `merchant_transactions(session, first, after, category_id, merchant, limit, offset)`: purchases and refunds with `Transaction.merchant == merchant`; order `date DESC, id DESC`; returns date, original description, type, amount.

**`services/reporting.py`**:

- Extract `_scope(session, category_id, month, week, year, date_from, date_to, shown_from, shown_to)`, returning the categories, chosen category, data span, timeframe, `start` and `after`, or `None` for no span. Both entry points use it.
- `spending_report(..., open_rank: int | None = None, page: int = 1)` fills the new fields.
- `merchant_panel(session, *, rank, page, category_id, <timeframe args>) -> tuple[TimeframeView, MerchantPanel] | None`, for the fragment. It runs only the scope, the top-merchants query and the one page of rows.
- A shared private helper builds the panel from the ranked list: valid when `1 <= rank <= len(top)`. The row total is the merchant's `count`; `page_count = max(1, ceil(count / size))`; use `build_pagination`, then take the offset from the clamped page.
- `movers` is `None` without a comparison. Otherwise call `spend_by_merchant` for both periods and `domain.reports.movers`. It is also `None` when `count == 0` and both lists are empty. When `count > 0` and nothing changed, both halves show their "Nothing" text.

**`web/routes/reporting.py`**: parameters, `Links` methods, fragment branch. Both branches pass the same context names that `_merchant.html` uses.

**Templates**: the three new partials, `_merchant.html`, and `index.html`. The breakdown is still included only when `report.count != 0`. What changed is included when `report.movers` is set, independent of `count`.

No JavaScript change: `app.js` already applies `data-percent` on load and after a swap, and `toggle once` needs no eval.

**Docs**: extend the README "Reporting" section and add a `CHANGELOG.md` entry, using fictional data only.

## Slices <!-- required -->

1. Thresholds, `domain/reports.movers`, unit tests.
2. Repository queries, service fields and `merchant_panel`, unit tests in `tests/unit/test_reporting_service.py`.
3. Biggest purchases and See all transactions (template, `Links.see_all`); enable AT-179 and AT-182.
4. What changed (partial); enable AT-177 and AT-178.
5. Top merchants: partials, `open` and `page`, the HTMX fragment, the grid layout; enable AT-180 and AT-181; route integration tests.
6. Performance test, hidden equivalence additions, screens, README, CHANGELOG. Then `factory/validate all` and look at `factory/screens/reporting*.png` against design section 8.

## Test Plan <!-- required -->

| Criteria | Tests |
|---|---|
| 1 | AT-180; unit: more than 10 merchants, a net-zero or negative merchant left out, tie order, category filter, `1 transaction` wording (route test) |
| 2 | AT-180, AT-181; integration: an HTMX request with the matching target returns only the fragment (no `<html`, no `report-total`); `open=<rank>` without HTMX renders the full page with `<details open>` and no `hx-get` on that row; closed rows hold no `report-transaction-row` |
| 3 | integration with `insert_rows`: 51 rows for one merchant give 50 on page 1 and 1 on page 2; page links keep category and `open`; `open=0`, `11`, `abc` and huge values open nothing; huge `page` is clamped; a stale rank over HTMX gives the reload message; no href on the page contains a merchant name; refund shown with minus sign and tag; unauthenticated HTMX request is redirected to login |
| 4 | AT-177, AT-178; unit for `movers`: `New` at previous 0 and below, unchanged left out, cap of 5, ties; service: empty current timeframe after a spending one lists falls, two empty periods give `None`, All time gives `None` |
| 5 | AT-179; unit: refunds and repayments excluded, amount then date then id order, cap of 10, category filter |
| 6 | integration: a refunds-only timeframe has no Biggest purchases or Top merchants heading; an empty timeframe keeps `report-empty` |
| 7 | AT-182; integration: href for month, custom range and All time, with and without category |
| 8 | new `tests/integration/test_reporting_performance.py`, modelled on `test_dashboard_performance.py`: 20,000 rows over ten years, 150 merchants, warm request then timed `/reporting?month=all`, and again with `category=`; assert `report-merchant-row` and `biggest-row` present and each under 1.0 s |
| 9 | `factory/validate screens`; AT-181 (browser); existing `tests/integration/test_reporting_browser.py` still passes |
| Hidden rows | `tests/integration/test_hidden_equivalence.py`: the report snapshots already compare the new `SpendReport` fields. Add `open_rank=1` to the month and category cases, and assert `top_merchants`, `biggest`, `movers` and `opened.rows` are non-empty for `report november` so nothing is compared empty with empty |

**Screens** (`tests/screens/test_screens.py`): `reporting` and `reporting-phone` are already listed. Change their path to `/reporting?open=1` and move them from `NEEDS_HISTORY` to `NEEDS_BUSY_MONTH`.

## Risks

- Merchant names now appear several times on the page (breakdown with a category, top merchants, movers), so an existing text-based locator or assertion in the reporting tests may become ambiguous. Narrow the locator by test id; never change acceptance assertions.
- `hx-boost` inside the panel relies on inherited `hx-target` and `hx-swap`. Check paging by hand or in the browser test with more than 50 rows; the plain links work without it.
- The 5-column Top merchants card is narrow at 1024 px. Check there that long names wrap and nothing scrolls sideways.
- All time now runs more queries. The performance test covers it; the existing `merchant` and `date` indexes should suffice.
- `open=N` can point to a different merchant after an import or edit (accepted in ADR-014).

## Decisions

Each is logged with `factory-state decision add`.

- What changed is shown whenever there is a comparison, including a timeframe with no spending if the earlier one had some; it is absent with no comparison or when neither has spending. The PRD hides it only when there is nothing to compare.
- Unchanged merchants are left out of What changed, equal changes are ordered by name, and an empty half says `Nothing rose` or `Nothing fell`. The PRD states "Nothing fell" and does not cover ties.
- Top merchants and Biggest purchases are left out, heading too, when empty; See all transactions shows whenever any transaction exists. This avoids extra empty messages.
- An opened merchant lists purchases and refunds only, newest first, refunds with a minus sign and tag, paged inside the panel. The list then matches the row's count and spend.
- An HTMX request for a rank that no longer exists gets a short "reload" fragment, so the whole page is never nested inside the panel.
- From 1024 px Breakdown (7 of 12) sits beside Top merchants (5), the rest full width; phones show all ten merchants. This follows the Dashboard cards and design section 8.
- The Reporting screens use the busy-month seed with the first merchant open, because the plain design history has too little November spending.
