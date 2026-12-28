# ADR-014: Reporting page and the merchants behind a category increase

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

## Context

Increment 6 (`factory/prds/006-change.md`) adds a Reporting page (any timeframe, one category or all), moves the "Spend over time" chart to it from the Dashboard, and shows on Insights the previous months and merchants behind a category increase. ADR-013 covers the timeframes of the Transactions page only. No earlier ADR covers comparing timeframes, chart buckets or merchant breakdowns. It must work under the CSP, without JavaScript for every link, in under 1 second with about 20,000 transactions, with no migration and no new dependency.

## Decision

### Shared timeframe

`TimeframeView` and the resolver move from `services/transactions.py` to `services/timeframes.py` (`resolve_timeframe`), with behaviour unchanged. `services/transactions.py` imports them, so `transactions.TimeframeView` still resolves and `list_transactions` is unchanged. The picker, arrows and range form move from `transactions/index.html` to a macro, `macros/timeframe_picker.html`, which takes the form's action and its extra hidden fields. Both pages use it, so ADR-013's address, fallback, arrow and range rules apply to Reporting as written.

### Address and routes

One route, `GET /reporting` (login required, reads only, `web/routes/reporting.py`): ADR-013's `month`, `week`, `year`, `from`, `to`, `shown_from`, `shown_to`, plus `category=<id>` (unknown or unusable means All categories), `open=<1-10>` (the rank of the opened top merchant) and `page`. Merchant names never go in an address, because the server's access log records addresses. Every picker link, arrow, range form and category form carries the category.

### Logic

- `domain/periods.py` gains `comparison_period(period)`: the previous week, month or year; for a custom range the same number of days immediately before; None for all time or when the dates would fall before year 1. `previous_period` is unchanged.
- `domain/report_buckets.py` (pure) chooses the bar unit (week and month: day; year: month; all time: month, or year above 24 calendar months; custom: day up to 31 days, month up to 24 calendar months, else year) and lists the buckets, each with its first day and day after the last, cut to the timeframe. All time runs from the first to the last date with data. Yearly buckets of a custom range that lie wholly outside the data are dropped from both ends, so a mistyped year cannot draw thousands of bars.
- There is no comparison when the comparison period is None or ends before the first visible transaction of any category.
- "No spending" means no purchase or refund in the timeframe for the chosen category.

### Series and reports

- A series key is the category, or the merchant when a category is chosen. The keys are ranked once, by net spend over the timeframe (positive only, `top_series`), and the chart and the merchant breakdown use that ranking. The top five are named; the rest form `All other categories` or `All other merchants`. In a bar each key's negative spend counts as 0 before summing.
- Breakdown: with All categories, every category with rows in the timeframe, as on the Dashboard. With a category chosen, the top five merchants and one `All other merchants` row, so the table stays small. Share is of the positive spends, one decimal. Change is against the comparison period, and is omitted when there is none. The doughnut draws the positive rows.
- Merchant series and slices take `--chart-1` to `--chart-5` in rank order and `--chart-13` for the rest. Categories keep their own colour.
- Top merchants: `TOP_MERCHANTS`, positive spend only. What changed: up to five with the largest rise and five with the largest fall, over merchants of either period; `New` means previous spend of 0 or less. Biggest purchases: 10 purchases by amount, then newest.
- The summary percentage is whole and appears only when the previous spend is above 0.
- New limits are named constants in `domain/thresholds.py`.

### Queries and service

`db/repositories/reports.py` gains aggregate queries, all `VISIBLE` (ADR-011) and range-filtered on `date`: spend by bucket (`strftime` day, month or year) and key; spend and count by key; biggest purchases; one merchant's transactions in a range, counted and paged. No query loads every row to add up in Python. `services/reporting.py` returns plain dataclasses and never commits.

### Top merchant transactions

Not in the page until asked for. Each merchant is a `<details>`. Opening it makes HTMX (`hx-trigger="toggle once"`, a plain event name, so no `eval`) load `GET /reporting?...&open=N` with `HX-Target: report-merchant-N`, which returns only `reporting/_merchant.html`. Without JavaScript the panel holds a link to the same address, which renders the whole page with that merchant open. The list is paged at `TRANSACTIONS_PAGE_SIZE` with the pagination macro.

### Chart

`web/charts.py` builds the bar data from the report: `labels`, `short_labels` (for narrow screens), `links` (one per bar, or null), `selected: -1`, `series` and `symbol`. `charts.js` goes to `links[i]` when a bar's column is pressed (index mode on x, so thin bars can be hit). Month and year buckets that overlap the data have a link keeping the category; day buckets and buckets outside the data have none, because ADR-013 would send those to another month. The hidden table holds the same links and is labelled by the heading (`over-time-heading`).

### Dashboard and navigation

The Dashboard loses the panel, `over_time` and `SPEND_OVER_TIME_MONTHS`. Its read still covers the selected month and the `AVERAGE_MONTHS` before it, so totals and averages are unchanged. It gains `See more in Reporting` (`/reporting?month=`). Reporting is in `nav_items` between Review and Insights and in `month_pages`, with its own icon. It sets the navigation's month only in month view; the category is never carried.

### Category increases

For each creeping category, `services/insights.py` adds to its `InsightItem` an optional `increase` view (default None): the spend of up to three months before the selected one that are inside the data, the selected month's spend, and up to five merchants whose spend in that category is above their own `monthly_average` over the category's average window, largest increase first, each with this month's spend, the increase and whether it is `New` (no positive spend in the window). One new visible query gives spend by month, category and merchant. The recommendation's title, detail, saving, ranking and dismissal are unchanged, as are its transactions. Only `insights/_recommendation.html` shows the view; the Dashboard cards and "Above your usual" do not.

## Consequences

- Reporting and Transactions cannot drift apart on what a timeframe means, and the category's `See all transactions` link lists what the report counted.
- Unit tests of the Dashboard's chart and `bars_data` move to the report (the PRD allows it). `TransactionList` and `list_transactions` are unchanged.
- The new queries join the hidden equivalence test. A performance test covers All time with 20,000 transactions.
- A shared `open=N` address can point at a different merchant after an import or edit.
- The bar presses need script; the table's links are the way without it.

## Amendment (increment 7, regular spending)

Added by RUN-2026-12-28-PROJECT-ARCHREV. See ADR-016.

- It replaces the "What changed" sentence under "Series and reports": only regular merchants are listed, there is no `New`, and the panel is headed `Changes in regular spending`. The rest stands.

## Alternatives Considered

- **Extend the Dashboard's `monthly_dashboard` and `_over_time`:** both are tied to one month and 12 fixed bars.
- **Read all rows and add up in Python:** simpler code, too slow and heavy for All time.
- **Put every top merchant's transactions in the page:** All time could mean thousands of rows.
- **`merchant=<name>` in the address:** puts statement text in the access log.
- **A JSON endpoint for the chart:** nothing else needs one; `data-chart` already works under the CSP.
