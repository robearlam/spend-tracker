# T021 — Category creep, frequent small purchases and biggest risers
Epic: E7
Milestone: M2
Depends on: T020
Size: M
Priority: 170
Acceptance tests: AT-061, AT-065

## Summary

The Insights page names categories that are well above their usual, merchants the user visits very often for small amounts, and the merchants whose spend grew the most, each with an estimated annual saving.

Design: `factory/design/screens/insights.png` (the "above average" section)

## Scope

In scope:
- **Category creep (rule 1):** a category's spend in the selected month is more than 20% and at least $20 above its 12-month average (the 12 calendar months before it, or as many as have data). Title `Eating Out & Takeaway is $90 (45%) above your 12-month average`; saving = excess x 12 (`$1,080/year`). Negative category totals are ignored. Needs 3 months of data (T020's rule).
- **Frequent small purchases (rule 4):** a merchant with 8 or more purchases under $25 each in the month. Text `20 purchases at EXAMPLE CAFE this month ($110). Halving that would save about $660/year`; saving = (the month's total for that merchant / 2) x 12. Needs 3 months of data.
- **Biggest risers (rule 6):** the 3 merchants whose spend this month grew most against their 12-month monthly average, minimum $30 increase; saving = increase x 12 (assumed, the PRD gives none). (assumed) A merchant whose category already has a category-creep recommendation is skipped, so the same money is not counted twice in the total. Record this in the decision log.
- Reuse T020's framework, windows and money wording; add the sections to the page in the mockup's places. Aggregate in SQL (monthly totals per category and per merchant over 13 months), not per-row loads.
- **Driver:** none new (`Site.insights` from T020).

Out of scope: recurring payments (T022), budgets (T023), dismissing (T024).

## Acceptance Criteria

- [ ] AT-061 and AT-065 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] Unit tests: creep boundaries (exactly 20%, 19%, $19.99 excess, $20.00 excess), fewer than 12 months of history, a refund-heavy category with a negative total; small purchases at 7, 8 and 9 purchases, a purchase of exactly $25 (not small), halving arithmetic; risers: top 3 only, $29.99 vs $30.00 increase, creep-category merchants skipped.
- [ ] An integration test seeds the PRD figures and checks the page text and linked transactions.
- [ ] `factory/validate all` passes.

## Notes

- AT-070 (ranking) needs this task's rules and T022's; it is turned on by T022.
