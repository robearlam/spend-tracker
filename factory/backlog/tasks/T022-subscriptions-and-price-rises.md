# T022 — Subscriptions audit, price rises and the ranked page
Epic: E7
Milestone: M2
Depends on: T019, T021
Size: L
Priority: 180
Acceptance tests: AT-062, AT-063, AT-064, AT-070

## Summary

The Insights page lists every recurring payment with its monthly and yearly cost, calls out several subscriptions in one category, and reports price rises on recurring payments. With this task the full ranked list exists.

Design: `factory/design/screens/insights.png` (recurring payments), `insights-phone.png` (list with totals on top)

## Scope

In scope:
- **Subscriptions audit (rule 2):** a recurring payment is the same merchant charged in at least 3 of the last 4 calendar months (ending at the selected month) at a similar amount (+-10%), using T019's `domain/recurring.py` helpers with these parameters. List each with its monthly and annual cost and the total (`$30.98/month`, `$371.76/year`). Notes: `New this quarter` for a subscription whose first-ever charge is in the last 3 months; and, for two or more recurring payments in one category, `You have 3 recurring payments in Subscriptions costing $515.76/year`. The audit is a recommendation entry with no saving of its own; the category call-out and each `New this quarter` note carry the saving (the annual cost of what they highlight), so nothing is counted twice. Applies from the first month it is possible, even under 3 months of data (T020's rule).
- **Price rises (rule 3):** recurring payments whose amount went up within the last 12 months. Title `<MERCHANT> went up $2.00/month`; saving = increase x 12 (`$24/year`). Uses the monthly figure format (`$2.00`) in the title and the compact format in the saving.
- **Ranking:** the page now ranks every rule together; entries with no saving come last; the total at the top equals the sum of listed savings. Turn on AT-070.
- **Recurring section** per the mockup (phone: list with totals on top).
- **Driver:** none new beyond T020's; add `data-testid="subscription-row"` with the merchant, monthly and annual cost for the T024 dismiss button.

Out of scope: dismissing (T024), budgets (T023).

## Acceptance Criteria

- [ ] AT-062, AT-063, AT-064 and AT-070 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] Unit tests: 3 of 4 months recurring, 2 of 4 not; +-10% boundary (16.99 vs 18.69 and 18.70); a subscription that stopped; `New this quarter` at the boundary month; category call-out only at 2 or more; annual cost arithmetic to the cent; a price rise inside and outside the 12-month window.
- [ ] The ranking unit test covers a mixed list from every rule and that the total equals the sum.
- [ ] The page still renders in time for a database with 5,000 transactions (extend the dashboard performance test pattern).
- [ ] `factory/validate all` passes.

## Notes

- The PRD's example total (`$1,764/year`) assumes no other recommendation; the acceptance test checks the page's own sums, and the unit test checks the PRD arithmetic.
