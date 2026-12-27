# Change Intake — Increment 6

PRD: factory/prds/006-change.md
Date: 2026-12-28

## Summary <!-- required -->

Add a **Reporting** page where spending can be explored for a week, month, year, all time or a custom range, compared with the previous timeframe, narrowed to one category, and broken down into reports (breakdown, top merchants, what changed, biggest purchases). The "Spend over time" chart moves there from the Dashboard and follows the chosen timeframe. On Insights, the recommendation for a category well above its 12-month average also shows the previous months and the merchants behind the increase, with a link into Reporting. Reporting joins the navigation. No data migration and no stack change.

## Behaviour Changes

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| Acceptance tests affected: "AT-157 (no caption text over the "Spend over time" chart) reads the chart on the Dashboard, so it must change: it makes the same checks on the Reporting page instead." Feature 6: "the panel is no longer on the Dashboard." | AT-157 | AT-173, which makes AT-157's checks on the Reporting page (`/reporting?month=2026-11`): the `Spend over time` heading is shown, the text `Spend by month and category` is not, and the table after the chart is labelled by `over-time-heading`. New tests also cover the Dashboard having no "Spend over time" heading or chart, and the `See more in Reporting` link. |
| Feature 7: "the same recommendation also shows the previous months and the merchants behind the increase (New Features, 5). When it appears, its title, saving, ranking and "Not relevant" are unchanged." | None | Nothing superseded. The recommendation only gains content. AT-061 and AT-070 stay unedited. |
| Navigation: "**Reporting** is added, (assumed) between Review and Insights." | None | Nothing superseded. New tests cover the item, its place and the carried month. |

Only AT-157 may be superseded in this increment, as the PRD's "Acceptance tests affected" says. This was checked against the acceptance test files and the shared driver `tests/support/site.py`: AT-157 is the only test that reads the chart on the Dashboard. AT-044 and the other dashboard tests read the `total`, `category-row` and `merchant-row` elements, which stay.

The PRD also names other tests that may be updated or moved for the chart: `tests/unit/test_reports_service.py`, `tests/unit/test_charts_data.py`, `tests/integration/test_dashboard_browser.py` (which also expects two charts on the Dashboard), `tests/integration/test_dashboard_routes.py` and `tests/screens/test_screens.py`.

## New Behaviour <!-- required -->

- **Reporting page** at `/reporting`, behind login, with the Transactions page's timeframe picker (Week, Month, Year, All time, Custom range; arrows; the end-before-start error). It opens on the latest month with data. Timeframe and category are in the address.
- **Summary.** Total spend (purchases minus refunds, without repayments or hidden transactions) and the change from the previous timeframe; `No earlier data to compare`; `No spending in this timeframe`; an empty state linking to Import when there are no transactions.
- **Spend over time** stacked bars: per day (week, month, custom up to 31 days), per month (year, shorter all time, custom up to 24 months) or per year. Top five series and `All other categories`; negative bar values count as zero. Month and year bars open that period, keeping the category. A screen reader table holds the same links.
- **Category picker** (one at a time, default All categories) narrowing the whole page; chart and breakdown then show merchants, top five and `All other merchants`. The category survives a timeframe change.
- **Reports.** Breakdown (doughnut and table with share and change), Top merchants (10, each opening to its transactions), What changed (up to five risen and five fallen, `New`), Biggest purchases (10), and `See all transactions` to the Transactions page with the same timeframe and category.
- **Insights.** A category-increase recommendation shows the selected month beside up to three previous months, up to five merchants behind the increase (this month, increase, `New`), and `See in Reporting`.
- **Links and navigation.** Reporting in the menu (needs an icon), carrying the chosen month; `See more in Reporting` beside "Spend by category" on the Dashboard.
- **Needed to support it.** Previous-period and bar-bucket logic for all five kinds (today's `previous_period` covers week, month and year only); aggregate queries by day, month, year, category and merchant, leaving hidden rows out (ADR-011); chart script support for day and year bars, merchant series and bar presses; an ADR for Reporting; screens for the new page; `CHANGELOG.md` and README updates. Loads in under 1 second with about 20,000 transactions. No new Alembic revision.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f06_dashboard_caption.py` — `/dashboard`: superseded by the PRD
- `tests/acceptance/test_f06_dashboard_caption.py` — `over-time-heading`: superseded by the PRD
- `tests/acceptance/test_f01_favicon.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working

No acceptance test file has an inline stand-in or subclass of an affected interface. Most reach the pages through the driver `tests/support/site.py` (`dashboard`, `insights`, `list_view`, `choose_timeframe`, `custom_range`), so the design must also keep what the driver relies on:

- Dashboard: `/dashboard?month=`, the test ids `total`, `category-row`, `category-name`, `category-spend`, `merchant-row`, `merchant-name` and `review-count`.
- Insights: `/insights?month=`, one `recommendation` element per recommendation, with `recommendation-title` and `recommendation-saving`, and `insights-total`. The driver finds a recommendation by the first element whose text contains a snippet, so the new months and merchants must not put another rule's wording or merchant ahead of it (AT-061 to AT-072).
- Transactions, if the timeframe picker is shared with Reporting: the test ids `timeframe-picker`, `month-label`, `month-prev`, `month-next` and `summary`, the choice link texts, and the custom range form with action `/transactions` (AT-140 to AT-145).

## Conflicts <!-- required -->

1. **The same recommendation appears elsewhere.** The category-increase recommendation is also among the Dashboard's top three, and its category is in Insights' "Above your usual" card. The PRD changes "Insights", and says everything else on the Dashboard is unchanged. Reading: only the recommendation on the Insights page gains the months, merchants and link; the Dashboard cards and "Above your usual" stay as they are.
2. **Month carried by the menu.** Menu links carry only a chosen month (ADR-013). The PRD asks the same for Reporting. Reading: a month is carried to and from Reporting; from a week, year, all-time or custom report the menu carries no timeframe, and the category is never carried by the menu.
3. **Design against PRD.** `factory/design/` still shows "Spend over time" on the Dashboard, no Reporting item in the navigation and no Reporting mockup. Reading: the PRD governs; the new page follows the existing tokens and components.
4. **Two "risers" on different baselines.** Insights' "biggest risers" rule compares merchants with their 12-month average; Reporting's "What changed" compares with the previous timeframe. Reading: both stand; the existing rule is not changed.

## Assumptions <!-- required -->

- The PRD's `(assumed)` items are accepted as written.
- The address uses `month=`, `month=all`, `week=`, `year=`, `from=` and `to=`, plus `category=<id>`, with ADR-013's fallbacks for unusable or out-of-range values. An unknown category means All categories.
- "Data" for the arrows and the default month means any visible transaction, whatever the category.
- `No earlier data to compare` applies when the previous timeframe ends before the first transaction. Otherwise it is compared even at `$0.00`, with no percentage (as the custom range example shows), and "What changed" is shown.
- A percentage appears only when the previous spend is above zero. The summary's percentage is whole, as in the PRD's examples; shares have one decimal.
- `No spending in this timeframe` means no purchases or refunds for the chosen category in it. Spend that is negative overall is still shown.
- Top merchants lists only merchants with positive spend, as on the Dashboard. Biggest purchases are purchases only.
- "Data covers more than 24 months" and "up to 24 months" count calendar months touched. A bar at the edge of a custom range counts only the days inside the range, and pressing it opens the whole month or year.
- With a category chosen, merchant series take colours from the chart tokens in rank order.
- On Insights, the existing list of transactions and the detail line stay. Previous months before the first data are left out; months inside the data with no spend show zero.
- `factory/packs/` does not exist, so no pack needs apply.

## Risks <!-- required -->

- **Shared timeframe code.** The picker, labels and custom range handling live with the Transactions page. Reusing them must not change that page (AT-140 to AT-148).
- **Removing the chart from the Dashboard.** The Dashboard's 12-month read also feeds its average, and its window constant is the chart's (`SPEND_OVER_TIME_MONTHS`). Removing the chart must leave the totals and averages unchanged.
- **Driver text matching.** More text and merchant names inside the category recommendation could make a driver `find` pick the wrong recommendation.
- **Performance.** All time with about 20,000 transactions needs aggregates in SQL; Top merchants' transaction lists could make the page very large for long timeframes.
- **Bar presses** need script, so the screen reader table's links are the only way without it. Thirty-one bars on a phone are narrow tap targets.
- **Eight navigation items** must still fit the sidebar, the icon-only sidebar and the phone drawer.
- **No mockup** for Reporting or the richer recommendation.
