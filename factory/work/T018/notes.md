# T018 orchestrator notes

- Plan and Build passed without send-backs. Build commit ddaed9a; `factory/validate all` passed per build record.
- Correctness pass (medium): 5 findings, all passed to QA as carry-forwards for confirm/reject.
  1. services/review.py:315 (important): median window drops same-day rows (`bisect_left` on date only). Same-day purchases and earlier rows of the same import don't count. Test only passes because rows sit on different days.
  2. db/repositories/flags.py:74 (nit): `first_positions` counts refunds/repayments as a prior row, so a merchant whose earliest row is a refund never counts as new.
  3. services/review.py:268 (nit): unusual-amount check runs on the Uncategorised fallback category, giving a second flag.
  4. tests/integration/test_review_routes.py:82 (nit): "WOOLWORTHS 1234 SYDNEY" looks like a real merchant, which breaks the AGENTS.md no-real-merchants rule.
  5. tests/integration/test_flag_performance.py:394 (nit): hard 1.0 s wall-clock assertion may be flaky on CI.
- Not verified by me: Build's validation claims beyond the commit's existence.

## Outcome
- QA round 1: Issues Found (one blocking: real merchant name in a test line this task added). Findings 1-3 and 5 were decided non-blocking per the plan; finding 4 confirmed.
- Fix pass 8a0f089. The correctness pass was not rerun, since the fix touched only one test line. QA round 2: Pass With Minor Issues.

## Follow-ups
- Replace real retailer names still in tests/integration/test_review_routes.py (lines ~31, ~502, from T017) and in src/spend_tracker/domain/data/starter_rules.toml (reported by Build; not verified by me). Add a retailer denylist to scripts/check_repo_hygiene.
- Decide whether same-day rows should count towards the unusual-amount median.
- Decide whether a refund as a merchant's earliest row should make the merchant "known".
