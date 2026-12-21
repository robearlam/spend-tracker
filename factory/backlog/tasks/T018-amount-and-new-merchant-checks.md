# T018 — Unusual amount and new merchant checks, with the history rule
Epic: E6
Milestone: M2
Depends on: T016
Size: M
Priority: 140
Acceptance tests: AT-054, AT-058, AT-059

## Summary

On import, a purchase more than three times its category's usual amount, or a first-ever payment to a merchant over $150, is flagged, but only when the database holds enough earlier history. A first bulk import of past years is therefore not flooded with flags.

Design: reason chips as in `review.png`

## Scope

In scope:
- **Pure functions in `domain/anomalies.py`:** median of amounts; `has_history(earliest_date, on_date)` (the earliest transaction in the database is at least 3 calendar months before `on_date`); `is_unusual_amount(amount, median)` (strictly more than 3x); `is_new_merchant_over(...)` (amount over 150, in the account currency's units, and no earlier transaction from that merchant).
- **Thresholds** in `domain/thresholds.py` with PRD names: `ANOMALY_AMOUNT_MULTIPLE = 3`, `ANOMALY_HISTORY_MONTHS = 3`, `ANOMALY_MEDIAN_MONTHS = 12`, `NEW_MERCHANT_MIN_MINOR = 15000`.
- **Checks in `services/review.py`**, added to the step T016 wrote, run on import only and never on older transactions when more history arrives later:
  - *Unusual amount*: a purchase whose amount is more than 3x the median purchase amount in its category over the 12 months before its date. (assumed) No flag when that category has no purchases in the window. Params: category name, multiple shown as a whole number.
  - *New merchant*: the first transaction ever from that merchant (merchant name, Feature 4) and over $150. When one import holds several from the same new merchant, only the earliest by date then id counts as the first.
  - Both apply only where `has_history` is true for the transaction's date. Refunds and repayments are not checked. "Earliest transaction" includes rows of the same import, so a 12-statement bulk import of 2025 checks rows from 10 April onwards but never the February purchase of AT-058.
- **Efficient:** no per-row queries. Load the earlier purchase amounts of the batch's categories once and the known merchants once; compute in Python with sorted lists. A performance test imports a batch of about 2,000 rows over 12 months and stays inside the budget the existing dashboard performance test uses.
- Several reasons on one transaction all show (the Review page already lists every flag).

Out of scope: the recurring price-change check (T019), re-checking old transactions.

## Acceptance Criteria

- [ ] AT-054, AT-058 and AT-059 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] Unit tests with the PRD's numbers: median $50 and $210 flagged, $150 exactly not flagged; $400 new merchant flagged with history and not flagged without; boundary of exactly 3 calendar months (earliest 10 Nov, transaction 10 Feb flagged, 9 Feb not); year-spanning and month-end dates (31 May vs 28 Feb).
- [ ] An integration test shows a transaction with two reasons (uncategorised and new merchant) lists both on `/review`.
- [ ] `factory/validate all` passes.

## Notes

- The wording function already exists (T016); this task only supplies params.
- Record each "(assumed)" choice in the build notes so QA can confirm it against the PRD.
