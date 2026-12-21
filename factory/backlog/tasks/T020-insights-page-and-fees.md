# T020 — Insights page, ranking, and the fees and interest rule
Epic: E7
Milestone: M2
Depends on: T010
Size: M
Priority: 160
Acceptance tests: AT-066, AT-067, AT-072

## Summary

An Insights page for the selected month lists recommendations ranked by estimated annual saving, with the total at the top. This task builds the page, the ranking and the rule framework, and delivers the first rule (fees and interest) and the "under 3 months of data" behaviour. Later tasks add the other rules into this framework.

Design: `factory/design/screens/insights.png`, `insights-phone.png`

## Scope

In scope:
- **Route and frame:** `/insights?month=YYYY-MM` (default: the latest month with data), the shared month picker, the nav item active, 1200 px content width, desktop and phone layouts. The PRD's ranked list sits above the mockup's sections; each mockup section with nothing to show says so in one muted line.
- **Framework** in `domain/insights.py` (pure): a `Recommendation` (kind, key, title, detail, saving in minor units or none, the transaction ids behind it); `rank()` sorts by saving, largest first, entries without a saving last, ties by kind then key; `total_saving()` sums the ranked savings. Unit-test the PRD's example: $1,080, $660 and $24 list in that order with total `$1,764/year`.
- **Thresholds** for all seven rules in `domain/thresholds.py` with PRD names (20% and $20 for creep, 3 of 4 months and 10% for recurring, 8 purchases under $25, minimum $30 for risers, 10% below the 3-month average, the 3-month data minimum, the fee keywords). Only the ones used here are wired now.
- **Service** `services/insights.py`: `insights_for_month(session, month)` returning dataclasses; the page, not the service, formats money.
- **Fees and interest (rule 5):** any transaction in the Fees & Interest category, or whose description contains `INTEREST`, `LATE FEE`, `OVERLIMIT`, `FOREIGN TRANSACTION FEE`, `INTL TRANSACTION FEE` or `CASH ADVANCE` (case-insensitive). Never assume the category exists (it can be deleted). Lists the month's matching transactions with their amounts; saving = the 12-month total ending at the selected month; includes the tip (paying the closing balance in full avoids interest; a no-foreign-fee card avoids FX fees), tied to the kind of charge found.
- **Under 3 months of data:** (assumed) fewer than 3 calendar months with transactions up to and including the selected month shows `Import at least 3 months of statements for recommendations` and only the rules that apply without history (fees now; subscriptions and budgets arrive in T022 and T023).
- **Linked transactions:** each recommendation has a collapsed list of the transactions behind it; each row links to `/transactions?month=YYYY-MM&q=<description>` for its month.
- **Money wording** (used by every F7 task): a `compact_money` filter (`web/formatting.py`) shows whole amounts without cents (`$1,080`, `$90`, `$630`) and others with cents (`$371.76`); zero-decimal currencies unchanged. Savings, excesses and budgets use it; monthly figures (`$2.00/month`, `$30.98/month`) and transaction amounts use the full `money` filter. Everything is in the account currency (AT-072: `£42.18`).
- **Driver:** implement `Site.insights(month)` (title, text, saving and the page total) and the `data-testid`s `recommendation`, `recommendation-title`, `recommendation-saving`, `insights-total`, `insights-section-empty`.

Out of scope: rules 1 to 4, 6 and 7, dismissing, the dashboard widget.

## Acceptance Criteria

- [ ] AT-066, AT-067 and AT-072 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The page matches `insights.png` and `insights-phone.png` for the sections that exist, tokens only; `factory/validate screens` renders them from the design dataset.
- [ ] Unit tests: ranking and total (the PRD example, ties, none-saving last), the 12-month window for the fees saving, each fee keyword, and `compact_money` for AUD, GBP and JPY.
- [ ] Integration tests: `/insights` needs login; an unknown or malformed month is handled as the dashboard does; an empty database shows the empty state.
- [ ] `factory/validate all` passes.

## Notes

- The saving formula for each rule is annual: this task fixes the convention (whole months of 12) so T021 and T022 follow it.
- Nothing is sent off the server and no AI is involved: rules are plain functions with unit tests.
