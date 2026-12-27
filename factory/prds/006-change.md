# Change PRD — Spend Tracker: Reporting page

## Goal

Add a Reporting page where the user can drill down into their spending for any timeframe, see how it breaks down by category, and narrow everything to one category to see where that money goes. The "Spend over time" chart moves there from the Dashboard. The Insights page ties in: when a category is well above its usual level in a month, it shows how that compares with previous months and which merchants the increase was spent at, so the user can be more conscious of it in future months.

## Changes to Existing Features

### Feature 6 (Dashboard): "Spend over time" moves to Reporting

**Today:** the Dashboard has a full-width "Spend over time" panel: a stacked bar chart of category totals for the 12 months ending at the selected month.

**New:** the panel is no longer on the Dashboard. The chart is on the Reporting page, where it follows the chosen timeframe (New Features, 2). Everything else on the Dashboard is unchanged, including the "Spend by category" doughnut and "Top merchants". (assumed) A `See more in Reporting` link beside the "Spend by category" heading opens Reporting for the month being shown.

Example: open the Dashboard for November 2026 → there is no "Spend over time" heading or chart; `See more in Reporting` opens Reporting on November 2026.

### Feature 7 (Insights): category increases show the merchants behind them

**Today:** a category more than 20% and at least $20 above its 12-month average gets a recommendation with the excess, the month's total, the average, an estimated saving and a list of all the category's transactions that month. It doesn't say which merchants caused the increase.

**New:** the same recommendation also shows the previous months and the merchants behind the increase (New Features, 5). When it appears, its title, saving, ranking and "Not relevant" are unchanged.

Example: today the user sees `Eating Out & Takeaway is $210 (140%) above your 12-month average` and a list of transactions; now they also see that `EXAMPLE DINER` is up $120 and `EXAMPLE BISTRO` is new at $80.

### Navigation

**Today:** Dashboard, Transactions, Import, Review, Insights, Categories & Rules, Settings.

**New:** **Reporting** is added, (assumed) between Review and Insights. (assumed) Like Dashboard, Transactions and Insights, it opens on the month chosen on the page the user came from.

Example: on the Dashboard for October 2026, press Reporting in the menu → Reporting opens on October 2026.

### Acceptance tests affected

- **AT-157** (no caption text over the "Spend over time" chart) reads the chart on the Dashboard, so it must change: it makes the same checks on the Reporting page instead.
- No other acceptance test should change. In particular AT-044 (Dashboard totals), AT-061 and AT-070 (category increase and ranking), and AT-140 to AT-145 (timeframes on the Transactions page) must pass unedited.

**Other tests affected:** unit, integration and screen tests that check the "Spend over time" chart on the Dashboard (in `tests/unit/test_reports_service.py`, `tests/unit/test_charts_data.py`, `tests/integration/test_dashboard_browser.py`, `tests/integration/test_dashboard_routes.py` and `tests/screens/test_screens.py`) may be updated or moved to match the behaviour described here.

## New Features

The examples below use this data, imported into an empty database for an AUD, `DD/MM/YYYY` user:

- `WOOLWORTHS 1234 SYDNEY` (Groceries): $200.00 on the 5th of August, September, October and November 2026.
- `EXAMPLE DINER` (Eating Out & Takeaway): $100.00 on the 10th of August, September and October 2026, and $220.00 on 10/11/2026.
- `EXAMPLE CAFE` (Eating Out & Takeaway): $50.00 on the 12th of August, September and October 2026, and $60.00 on 12/11/2026.
- `EXAMPLE BISTRO` (Eating Out & Takeaway): $80.00 on 20/11/2026 only.

### 1. Reporting page and timeframe

- A new page, **Reporting**, (assumed) at `/reporting`.
- It uses the timeframe picker already on the Transactions page, with the same choices and rules: **Week**, **Month**, **Year**, **All time** or **Custom range**, with previous and next arrows for Week, Month and Year.
- It opens on the latest month with data. (assumed) The timeframe and category are part of the page's address, in the same form as on the Transactions page, so they survive a reload.
- The top of the page shows the total spend for the timeframe and the change from the previous one.
- (assumed) The previous timeframe is the week, month or year before. For a custom range it is the same number of days immediately before it. All time has no comparison. With no data that early, it says `No earlier data to compare`.
- (assumed) Whole timeframes are compared, even if the latest one isn't finished yet, as on the Dashboard.
- Spend is counted as everywhere else: purchases minus refunds, by transaction date, without repayments or hidden transactions.
- (assumed) With no transactions at all, the page shows an empty state with a link to Import. A timeframe with no spending shows `No spending in this timeframe`.

**How you'd know it works:**
- Month, November 2026 → total `$560.00`, up `$210.00` (60%) from October 2026.
- Year, 2026 → total `$1,610.00`, `No earlier data to compare`.
- Week, 09/11/2026 – 15/11/2026 → total `$280.00`, up `$80.00` (40%) from the week before.
- Custom range, 01/11/2026 to 10/11/2026 → total `$420.00`, compared with 22/10/2026 to 31/10/2026 (`$0.00`), with no percentage.
- Custom range, 10/11/2026 to 01/11/2026 → `The end date must be on or after the start date`; the report doesn't change.

### 2. Spend over time for the chosen timeframe

- The "Spend over time" stacked bar chart covers the chosen timeframe and shows the category breakdown in each bar.
- The bars divide up the timeframe: Week and Month have one bar per day; Year has one per month. (assumed) All time has one per month, or one per year when the data covers more than 24 months. A custom range has one per day up to 31 days, one per month up to 24 months, and one per year beyond that.
- (assumed) As today, the five biggest categories are named and the rest are `All other categories`, in each category's own colour. A category whose refunds beat its purchases in a bar counts as zero in that bar.
- Pressing a month's bar opens that month, keeping the chosen category. (assumed) Pressing a year's bar opens that year, and a day's bar does nothing.
- (assumed) The screen reader table stays, labelled by the heading, and holds the same links as the bars.

**How you'd know it works:**
- Year, 2026 → 12 bars. August, September and October each show Groceries $200.00 and Eating Out & Takeaway $150.00; November shows $200.00 and $360.00; the other months are empty.
- Press the November bar → Reporting shows Month, November 2026.
- Month, November 2026 → 30 bars, with spend on the 5th ($200.00), 10th ($220.00), 12th ($60.00) and 20th ($80.00).

### 3. Refine by category

- A category picker, starting at **All categories**, narrows everything on the page to one category: the total, the comparison, the chart and every report.
- One category can be chosen at a time.
- With a category chosen, the chart and the breakdown show merchants instead of categories. (assumed) The five biggest are named and the rest are `All other merchants`.
- (assumed) Pressing a category in the breakdown chooses it, the same as the picker.
- The category stays chosen when the timeframe changes.

**How you'd know it works:**
- Month, November 2026, Eating Out & Takeaway → total `$360.00`, up `$210.00` (140%) from October 2026. The breakdown is `EXAMPLE DINER` $220.00 (61.1%), `EXAMPLE BISTRO` $80.00 (22.2%), `EXAMPLE CAFE` $60.00 (16.7%).
- Then switch to Year → 2026, still Eating Out & Takeaway, total `$810.00`.

### 4. Reports: where the money went

For the chosen timeframe and category, the page shows these reports below the chart:

- **Breakdown**: a doughnut and table of each category's spend, share, and change from the previous timeframe, largest first (merchants when a category is chosen).
- **Top merchants**: the 10 merchants with the most spend, each with its spend and number of transactions. A merchant opens to list its transactions in the timeframe.
- **What changed**: the merchants whose spend rose most from the previous timeframe, and those that fell most, (assumed) up to five of each, with both amounts. A merchant with no spend in the previous timeframe is marked `New`. It isn't shown when there is nothing to compare.
- **Biggest purchases**: the 10 largest single purchases, with date, description, category and amount.

(assumed) A `See all transactions` link opens the Transactions page with the same timeframe and category.

**How you'd know it works:**
- Month, November 2026, all categories → the breakdown lists Eating Out & Takeaway $360.00 (64.3%, up $210.00) and then Groceries $200.00 (35.7%, no change).
- The same month → What changed lists `EXAMPLE DINER` up $120.00 ($100.00 to $220.00), `EXAMPLE BISTRO` up $80.00, `New`, and `EXAMPLE CAFE` up $10.00. Nothing fell.
- The same month → Biggest purchases starts with `EXAMPLE DINER` $220.00, then `WOOLWORTHS` $200.00.
- Year, 2026, Eating Out & Takeaway → Top merchants lists `EXAMPLE DINER` first, $520.00 from 4 transactions; opening it lists those 4.

### 5. Insights: which merchants caused an increase

- A category counts as blown out by the existing rule: more than 20% and at least $20 above its 12-month average. The rule isn't changed.
- Its recommendation shows the category's spend in the selected month beside each of the previous three months (fewer when there is less data).
- It lists the merchants behind the increase: (assumed) up to five whose spend in that category is above their own average over the months used for the category's 12-month average, largest increase first, each with this month's spend and the increase. A merchant with no spend in those months is marked `New`.
- A `See in Reporting` link opens Reporting on that month and category.

**How you'd know it works:**
- Insights, November 2026 → `Eating Out & Takeaway is $210 (140%) above your 12-month average`, saving `$2,520/year`. It shows August, September and October at $150.00 each beside November at $360.00.
- The same recommendation lists `EXAMPLE DINER` $220.00 (up $120.00), `EXAMPLE BISTRO` $80.00 (up $80.00, `New`) and `EXAMPLE CAFE` $60.00 (up $10.00), in that order.
- Press `See in Reporting` → Reporting shows Month, November 2026, Eating Out & Takeaway.
- Groceries is at its usual $200.00 → it has no such recommendation.

## Compatibility

No breaking changes beyond those listed above. Existing addresses, forms and the CSV export stay the same. No data migration is needed.

## Stack Changes

None. The page uses the existing stack and styling (FastAPI, Jinja2, HTMX, Chart.js, Tailwind 4 + daisyUI 5, tokens from `factory/design/`), matches the current pages in light and dark mode, and works on a phone. The existing security rules still apply: no inline scripts and no third-party origins. (assumed) Reporting loads in under 1 second with 10 years of data (about 20,000 transactions), All time included.

## Out of Scope

- (assumed) Exporting, printing or emailing reports.
- (assumed) Saving a report or a favourite set of filters.
- Choosing several categories at once.
- (assumed) Comparing two timeframes of the user's choice.
- (assumed) Changing the timeframe on the Dashboard or Insights: both keep their month picker.
- (assumed) New alerts on the Dashboard or by email.
- AI-generated summaries: the reports and insights stay rule-based.

## Environment

None.
