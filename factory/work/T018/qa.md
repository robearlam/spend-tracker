# QA Review — T018: Unusual amount and new merchant checks, with the history rule

Task: T018
Run: RUN-2026-12-21-T018-QA-2
Base commit: f95d7a531a9bf0e14b52a91677f93a9281f84807

## Verdict

Pass With Minor Issues

Round 2, full re-review. The round 1 blocking issue is fixed in 8a0f089. `factory/validate all` reproduces as PASS (5/5, 1579 passed, 25 skipped; screens 17 passed, 2 skipped as pending F7). The remaining issues are non-blocking.

## Acceptance Criteria Review

- AT-054, AT-058, AT-059 are enabled, pass, and unchanged. The diff of `tests/acceptance/test_f05_anomalies.py` is three deleted `@pytest.mark.skip` lines only. `PENDING_CHECKS` stays for the T019 price-change test. `factory/backlog/acceptance.toml` is flipped for exactly those three. Met.
- Unusual amount: strictly over 3x the median of same-category purchases from 12 calendar months before to the day before the date. An empty window means no flag. Params are `category` and `multiple` 3 (`services/review.py` `_unusual_amounts`, `domain/anomalies.py`). Met.
- New merchant: lowest `(date, id)` over all rows of the merchant, strictly over 15000, param `threshold_minor`. Met.
- History rule: `has_history` is applied to every candidate, with the earliest date taken across the database. Met.
- Refunds and repayments are never checked, because `batch_purchases` selects purchases only. Met.
- Several reasons on one card: `test_a_card_shows_every_reason_it_was_flagged_for` shows both chips. Met.
- Idempotency: `flagged_pairs` guards the new reasons, and `uncategorised_ids` excludes rows already flagged. Met.
- Performance: 2,000 rows are flagged under 1.0 s, with a statement-count test in `test_review_checks.py`. Met.
- No mockup is named, so no screen comparison was needed. No `.github/workflows/` change. Earlier acceptance files were touched only to remove this task's three skip decorators.

## Correctness Pass Findings

Round 1 findings, carried forward as decided. I did not re-run the code review.

1. Same-date rows are excluded from the median window. Spec question, non-blocking. The plan says the window ends the day before. Already logged in the decision log.
2. A refund counts as a merchant's earliest row. Spec question, non-blocking. The plan says all rows of that merchant. Already logged.
3. The Uncategorised fallback category gets the unusual-amount check. Spec question, non-blocking. It is recorded in the plan's Risks. Already logged.
4. The 1.0 s performance assertion is not a defect. The plan requires it. Non-blocking.
5. Real merchant name added in the new route test. Confirmed in round 1 and now fixed (see Issues).

## Verification of the round 1 fix

- Commit 8a0f089 changes only `tests/integration/test_review_routes.py`. The new test now uses `EXAMPLE GROCER 1234 SYDNEY` with `teach={"EXAMPLE GROCER": "Groceries"}`.
- `Builders.import_rows` supports `teach` (`tests/support/builders.py:134`). It categorises the first match by hand, which creates a learned rule and re-categorises the others, so the test still has 5 months of Groceries history. The test passes in the full run.
- I searched every file the task changed (`src/` and `tests/`) for common real retailer, bank and issuer names, and also for upper-case merchant-style string literals. No real name was added by base..HEAD. The test fixtures use `EXAMPLE ...` names.
- The only `WOOLWORTHS` occurrences in that file are lines 31 (`CATEGORISED`) and 502. Both are in the base commit, from T017, and are not in this task's diff. They are not attributable to T018.

## Issues

1. Non-blocking, Low. Same-day rows are not in the median window (spec question, finding 1).
2. Non-blocking, Low. A merchant whose first row is a refund is never "new" on its first purchase (spec question, finding 2).
3. Non-blocking, Low. An uncategorised row can carry both an uncategorised flag and an unusual-amount flag, with the median taken over Other (finding 3).
4. Non-blocking, Low. The wall-clock performance test could be flaky on slow CI. It has about 10x headroom in the build run.
5. Non-blocking, Medium. The real retailer name `WOOLWORTHS` remains in `tests/integration/test_review_routes.py` at lines 31 and 502. It dates from T017, not this task. It breaks the no-real-merchants rule, and the hygiene script does not catch it. It does not block T018 because this task did not add it.

## Test Coverage Review

- Domain: parametrised tests for `median`, `is_unusual_amount`, `is_new_merchant_over` and `has_history`, with month-end, leap-year and year-spanning cases.
- Service: `tests/unit/test_review_checks.py` covers the flag, no-flag and idempotency cases, the statement-count test and re-check behaviour. It uses `db_session` and the shared fakes, with no inline stand-ins.
- Integration: two reasons on `/review` and the performance test.
- Acceptance: the three PRD examples, active and unchanged.
- Gap: no test pins down same-day rows (finding 1). This is acceptable given the plan.

## Follow-ups

Candidate follow-up task (non-blocking):

- Replace `WOOLWORTHS` in `tests/integration/test_review_routes.py` (lines 31 and 502) with a fictional `EXAMPLE ...` name.
- Add a hygiene-script denylist of common real retailer names, so this is caught mechanically.
- Decide with the PRD owner whether same-day rows count in the median window.
- Decide whether refund rows count towards a merchant's "first payment".
- Consider excluding the Uncategorised fallback category from the unusual-amount check.
