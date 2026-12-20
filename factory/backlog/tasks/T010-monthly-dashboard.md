# T010 — Monthly dashboard
Epic: E4
Milestone: M1
Depends on: T009
Size: L
Priority: 60
Acceptance tests: AT-003, AT-019, AT-044

## Summary

The dashboard shows spending by calendar month: the total with change against the previous month and the 12-month average, spend by category, spend over the last 12 months, the top merchants, and the month's transactions.

Design: `factory/design/screens/dashboard.png`, `dashboard-empty.png`, `dashboard-phone.png`

## Scope

In scope:
- **Report service** (`services/reports.py`, SQL aggregation on integer minor units): spend for a month = purchases minus refunds, repayments excluded, by the effective date and category. Total, change vs the previous month and vs the 12-month average (intake ambiguity 10: months from the first data month, capped at 12, up to the month before the selected one), spend by category (table plus doughnut), stacked bar of category totals for the last 12 months, top 10 merchants by spend, and a transaction list (reusing T006) filterable by category and searchable.
- **Charts**: Chart.js (vendored), configured from external JS and `data-` attributes, no inline scripts or styles; negative category totals are shown in the table and clamped in the doughnut; a visible table is the text equivalent. Chart colours come from the category's colour index.
- **States**: the default month is the latest with data; a month with no transactions but data elsewhere shows `$0.00` cards and "No spending in this month"; no data at all shows `dashboard-empty`. The phone layout is a single column (category list top 5 with "Show all", merchants top 5 with "Show top 10").
- **Hooks**: the review callout, budgets stat and top-3 recommendations of the mockup are omitted (M2) with clear template slots.
- **Performance**: indexes of ADR-004 are used; an integration test seeds about 20,000 transactions and the dashboard responds in under 1 second.
- **Driver**: implement `Site.dashboard` (`total`, `by_category`, `top_merchants`, `text`).

Out of scope: budgets, unreviewed count, recommendations (M2).

## Acceptance Criteria

- [ ] AT-003, AT-019 and AT-044 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The dashboard matches `dashboard.png`, `dashboard-empty.png` and `dashboard-phone.png` in layout, components and states at desktop and phone width, apart from the M2 widgets; the three screens move to DELIVERED.
- [ ] Unit tests for the report functions: month boundaries (31 January, 1 March, leap day), a purchase and a refund in one category, negative category totals, repayments excluded, a statement spanning two months, the 12-month average with fewer than 12 months of data.
- [ ] Integration test with about 20,000 transactions responds in under 1 second.
- [ ] No inline script or `style=` attribute on the page (CSP test), and no console errors in a browser test.
- [ ] Amounts and dates use the account's currency and date format (AT-003).
- [ ] `factory/validate all` passes.

## Notes

- AT-019 (Layout A) lives here because it asserts the November and October totals through the dashboard.
- The month picker is shared with T006; do not fork it.
