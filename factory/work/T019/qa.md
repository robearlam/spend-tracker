# QA Review — T019: Recurring payment price-change check

Task: T019
Run: RUN-2026-12-21-T019-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

`factory/validate all` was reproduced: RESULT PASS (5/5). That covers lint, typecheck, build, test (1618 passed, 24 skipped) and screens. All issues below are non-blocking.

## Acceptance Criteria Review

- AT-055 enabled and passing: met. The diff to `tests/acceptance/test_f05_anomalies.py` removes only the skip decorator and the now-unused `import pytest`. The assertions are untouched. `factory/backlog/acceptance.toml` is set to `enabled = true`.
- `domain/recurring.py` is pure and holds `similar_amount`, `percent_change`, `group_by_month`, `latest_recurring_amount` and `is_price_change`: met. It uses integer maths only and no flag wording. It imports only `domain/thresholds`.
- Constants in `thresholds.py` (`RECURRING_MIN_CHARGES` 3, `RECURRING_GAP_DAYS_MIN` 25, `RECURRING_GAP_DAYS_MAX` 35, `PRICE_CHANGE_PERCENT` 10): met.
- Unit tests for the listed cases: met. `tests/unit/test_recurring.py` and the new tests in `tests/unit/test_review_checks.py` cover them.
- A purchase can carry both `unusual_amount` and `price_change`, and Review lists both chips: met. An integration test was added in `tests/integration/test_review_routes.py`.
- The check runs only where `has_history` holds, only inside `flag_batch`, and only for purchases. It never runs twice for the same transaction: met. The check sits inside the `if candidates:` block and skips pairs already in `existing`. `merchant_purchase_history` filters on the purchase type.
- `factory/validate all` passes: met (reproduced).
- No UI, route, template or schema change: confirmed by the diff. No screens are named by the task, so there is no mockup comparison.
- No `.github/workflows/` change.
- Earlier acceptance tests: only AT-055 was touched. No assertion of an active test was weakened.

## Correctness Pass Findings

1. `review.py:230`, new charge's cadence not tested. This is a spec question, not a defect. The plan's Approach and Decisions record "the new charge's own gap to the previous one is not tested", following the task text's earlier-charges-only definition. The scenario is real: a one-off 40.00 in September after Jan to Mar charges would be flagged. It is non-blocking, and the decision was logged. It is a follow-up candidate.
2. `recurring.py:54`, baseline is the single latest charge. This is a spec question. The plan says "latest earlier charge", and the PRD example compares with the latest price. A pro-rated charge followed by a normal one can flag. It is non-blocking and a follow-up candidate.
3. `review.py:156`, `flag_batch` docstring omits the price-change check. Confirmed as a nit and non-blocking.
4. `recurring.py:30`, `group_by_month` is unused in `src`. Rejected as a defect: the plan says it is for T022 reuse. It is dead code until then.
5. `recurring.py:25`, shown percent is rounded while the flag uses the exact ratio. This is a spec question. A plan decision records it, and the PRD example shows 11.8% as 12%. It is non-blocking.
6. `flags.py:147`, `merchant_purchase_history` loads all history for the batch's merchants. This is a confirmed performance observation. It is one query, and the statement-count and performance tests pass. It is non-blocking.

## Issues

1. Low, non-blocking: the new charge is not checked against the monthly cadence (finding 1). A one-off purchase after a lapse can be flagged as a price change. It does not break an acceptance criterion, because the plan and task define recurrence from earlier charges only.
2. Low, non-blocking: the baseline is the single latest charge, with no agreement check across the three charges (finding 2). It can give a false positive after a pro-rated charge. It is outside normal use and matches the plan.
3. Low, non-blocking: the `flag_batch` docstring does not mention the price-change check.
4. Low, non-blocking: a build deviation, accepted. The shared `_history` helper in `test_review_checks.py` now alternates the 10th and the 25th so its merchant is not recurring. The assertions are unchanged. It is an internal unit-test helper, not an acceptance test, and it was recorded as a decision.
5. Low, non-blocking: the mock-based `PENDING_CHECKS` constant in the acceptance module may now be unused. It is left in place on purpose.

## Test Coverage Review

- Every criterion has a test that would fail without the change. The AT-055 acceptance test covers the main scenario. The domain tests are table-driven (similar_amount boundary, percent_change rounding, gap bounds, same month, year boundary). The service tests cover flag values, exactly 10%, refunds, idempotence and the count. The integration test covers two chips on Review.
- Performance and statement-count tests still pass. No new stand-ins of internal interfaces were added in acceptance tests.
- A check I could not run: none.

## Follow-ups

Candidate follow-up task: tighten the price-change check against false positives. First, require the new charge to fall within the monthly gap of the latest earlier charge. Second, require the last three amounts to agree within tolerance, or compare against their median. Also update the `flag_batch` docstring, and consider restricting the history query to the batch's date range. This needs a PRD call on "roughly monthly".
