# Build Record — T018: Unusual amount and new merchant checks, with the history rule

Task: T018
Run: RUN-2026-12-21-T018-BUILD-2 (fix pass; first pass RUN-2026-12-21-T018-BUILD, commit `ddaed9a`)
Date: 2026-12-21

## Summary

`flag_batch` now flags two more reasons on import: a purchase over 3x its category's median purchase in the previous 12 months (`unusual_amount`, params `category` and `multiple` 3), and a first-ever payment to a merchant over $150 (`new_merchant`, param `threshold_minor` 15000). Both run only where the database holds at least 3 calendar months of history before the transaction's date. Refunds and repayments are never checked for them. Re-running `flag_batch` adds nothing twice, and the return value is the count of distinct transactions newly flagged. No UI, route, schema or migration change.

Plan slices 1 to 6 were all done in order.

- Domain (`anomalies.py`): `median` (exact `Fraction`), `add_months` (month-end clamp), `has_history`, `median_window_start`, `is_unusual_amount`, `is_new_merchant_over`. `add_months` lives in `anomalies.py` (no new module).
- Thresholds: `ANOMALY_AMOUNT_MULTIPLE`, `ANOMALY_HISTORY_MONTHS`, `ANOMALY_MEDIAN_MONTHS`, `NEW_MERCHANT_MIN_MINOR`.
- Repository (`flags.py`): `earliest_transaction_date`, `batch_purchases`, `category_purchase_history`, `first_positions`, `flagged_pairs`, each one SQL statement.
- Service: `flag_batch` does a fixed set of bulk reads, then slices date-sorted history lists with `bisect` for each median window. Statement count depends on the number of categories involved, not on rows.

Assumed choices for QA to confirm against the PRD:

- (assumed) The median window is same-category purchases only, from 12 calendar months before to the day before the transaction, including earlier rows of the same import.
- (assumed) `has_history` clamps month ends and uses the earliest transaction of any type, including the importing batch.
- (assumed) The new-merchant threshold is 15000 hundredths for every currency, strictly over. "First" means the lowest `(date, id)` across all rows of that merchant name.

Decided while building (follows the plan, no deviation): the chip shows the threshold multiple 3, not the real ratio. `flag_batch` adds no log line of its own because `confirm_import` already logs the flagged count.

## Files Changed

- `src/spend_tracker/domain/thresholds.py`
- `src/spend_tracker/domain/anomalies.py`
- `src/spend_tracker/db/repositories/flags.py`
- `src/spend_tracker/services/review.py`
- `tests/unit/test_anomalies.py` (domain tests)
- `tests/unit/test_review_checks.py` (new; service tests, including the statement-count test)
- `tests/integration/test_review_routes.py` (two reasons on `/review`)
- `tests/integration/test_flag_performance.py` (new; 2,000 rows under 1.0 s)
- `tests/acceptance/test_f05_anomalies.py` (skip decorators deleted on three tests, nothing else)
- `factory/backlog/acceptance.toml` (AT-054, AT-058, AT-059 `enabled = true`)

## Fix Pass (QA blocking issue)

`tests/integration/test_review_routes.py` (`test_a_card_shows_every_reason_it_was_flagged_for`) used a real retailer name that this task added. It is now `EXAMPLE GROCER 1234 SYDNEY`. The old name matched a starter rule and so was categorised. A fictional name would not match one, so the import now passes `teach={"EXAMPLE GROCER": "Groceries"}`, which creates a learned rule. The five history rows stay categorised and only the appliance purchase is flagged, as before. Only the line this task added changed; the `CATEGORISED` constant at line 31 is from an earlier commit and was left alone.

## Validation Evidence

- `factory/validate all`: PASS (5/5), run on this fix pass.
  - lint: PASS (ruff, format, import-linter 4 kept 0 broken, bandit, hygiene clean)
  - typecheck: PASS (mypy strict, 198 source files)
  - build: PASS
  - test: PASS, 1579 passed, 25 skipped (all pending F7, F9 Docker, F10, and the F5 price-change test)
  - screens: PASS, 17 passed, 2 skipped (F7 insights)
- Commit: see the fix-pass commit for run RUN-2026-12-21-T018-BUILD-2.

## Acceptance Tests Enabled

- AT-054 `test_f05_amount_over_three_times_the_category_median_is_flagged`
- AT-058 `test_f05_bulk_import_of_past_year_only_flags_uncategorised`
- AT-059 `test_f05_new_merchant_over_150_is_flagged_once_history_exists`

Skip decorator deleted only; `enabled = true` set in `factory/backlog/acceptance.toml`. All three pass. `PENDING_CHECKS` stays for the price-change test (T019).

## Standards Additions

None.

## Follow-ups

- An uncategorised row is in Other, so its median comes from other Other purchases; a noisy Other could flag often (plan risk, left as the PRD words it).
- Merchant renames (Feature 8) do not re-check flags, in line with "not re-run".
