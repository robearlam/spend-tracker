# T019 — Recurring payment price-change check
Epic: E6
Milestone: M2
Depends on: T018
Size: S
Priority: 150
Acceptance tests: AT-055

## Summary

A payment that recurs about monthly and changes by more than 10% is flagged on import (`Recurring payment increased 12%`). The recurrence detection is written once, in the domain layer, for the Insights rules (T022) to reuse.

## Scope

In scope:
- **`domain/recurring.py`** (pure): from one merchant's dated amounts, decide whether it recurs roughly monthly and give its latest earlier amount. (assumed) Recurring for this check = at least 3 earlier charges from the merchant whose consecutive gaps are each 25 to 35 days. Constants in `domain/thresholds.py`: `RECURRING_MIN_CHARGES`, `RECURRING_GAP_DAYS` (min and max), `PRICE_CHANGE_PERCENT = 10`.
- **Check in `services/review.py`:** a purchase whose merchant recurs and whose amount differs from the latest earlier charge by more than 10% gets a `price_change` flag with the signed whole-number percentage (11.8% shows as 12%). Only where T018's `has_history` is true. Run on import only.
- **Reusable helpers** that T022 needs and that this task owns: group a merchant's transactions by calendar month, and `similar_amount(a, b, tolerance_percent)`. Keep them free of F5 wording so the subscriptions audit can use a different window (3 of the last 4 months, +-10%).

Out of scope: any Insights page work; flagging decreases differently from increases (both flag; the chip says `decreased`).

## Acceptance Criteria

- [ ] AT-055 is enabled (skip decorator deleted, nothing else changed) and passes.
- [ ] Unit tests: Netflix 16.99 six months then 18.99 flagged `increased 12%`; 16.99 then 15.00 flagged `decreased 12%`; exactly 10% not flagged; only two earlier charges not recurring; a gap of 40 days not recurring; two charges in the same month; a year boundary (Dec to Jan).
- [ ] The unusual-amount and price-change checks can both flag one row, and the page shows both chips.
- [ ] `factory/validate all` passes.

## Notes

- Amounts compared are effective amounts of purchases only; refunds in the series are ignored.
