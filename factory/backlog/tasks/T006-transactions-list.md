# T006 — Transactions list and display formats
Epic: E2
Milestone: M1
Depends on: T003, T005
Size: M
Priority: 35
Acceptance tests: AT-004, AT-005, AT-007, AT-016, AT-027, AT-028, AT-029

## Summary

After an import the user can see their transactions: a month at a time, searchable, filterable by category and type, with amounts and dates shown in the account's currency and date format everywhere. Changing the currency or date format in Settings changes only how things are shown.

Design: `factory/design/screens/transactions.png`, `transactions-phone.png`

## Scope

In scope:
- **Transactions page** (`/transactions?month=YYYY-MM`): the month picker (‹ Month YYYY ›, next disabled on the latest month with data, the selected month carried between Dashboard, Transactions and Insights), search by description, category filter, type filter (All, Purchases, Refunds, Repayments), pagination, rows grouped by day on phones, repayment rows muted and tagged "Repayment · not counted", refunds tagged with a minus sign, the empty states ("No transactions match" with Clear filters). Rows show the date as `<time datetime="YYYY-MM-DD">` in the account's date format, the printed description in mono, the merchant name, category tag, amount.
- **Month filter**: `month` omitted means every month for the driver; the page defaults to the latest month with data. Months group by calendar month of the effective date (PRD F6).
- **Display everywhere**: a Jinja `money` and `date` filter built on `domain/money.py` and `domain/dates.py` (T001) using the account's settings; zero-decimal currencies show no decimals; negative values use the real minus sign.
- **Driver**: implement `Site.transactions` (`data-testid` attributes as in T005, plus `id`, `edited`, `note` slots that stay empty until T009 and T012).
- **Screens**: implement `Builders.seed_design_dataset()` fully (the mockups' fictional data through real imports of generated PDFs) if T005 left it partial.

Out of scope: editing (T009 category, T012 other fields), the dashboard (T010).

## Acceptance Criteria

- [ ] AT-004, AT-005, AT-007, AT-016, AT-027, AT-028 and AT-029 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The transactions page matches `transactions.png` and `transactions-phone.png` in layout, components and states at desktop and phone width; both screens move to DELIVERED in `tests/screens/test_screens.py`. The row edit affordance is present but inert until T009.
- [ ] Integration tests: unauthenticated redirect; filters (search, category, type) combine; pagination boundaries; an unknown month falls back to the latest with data.
- [ ] Unit tests for the month and grouping helpers: month ends, 31 December, 1 January, leap-year 29 February.
- [ ] Changing currency or date format in Settings changes the display on this page on the next request and never the stored values (covered by AT-005 and AT-007).
- [ ] `factory/validate all` passes.

## Notes

- AT-016 sits here because it needs T003 (the CLI) and an imported, listed transaction.
- AT-027, AT-028 and AT-029 prove the upload path saves nothing or everything, which needs this page to observe.
