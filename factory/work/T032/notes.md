# T032 notes

- Plan: planner did not run factory-verify; state advance accepted it.
- Build: commit e186edc, validate all 5/5. Deviation: tests/support/starter.py (data-driven starter rules) instead of the plan's two options; recorded in decisions.
- Remaining real names deliberately left: starter_rules.toml, frozen acceptance tests, tests/unit/test_starter_rules.py, one payment-processor prefix in test_merchant.py. These need a human ruling.
- Correctness pass: 5 findings, all nits. QA ruled Pass With Minor Issues. The QA agent wrote qa.md (and a copy at review.md), because I gave it a wrong artifact path.
- Not independently re-run: factory/validate all (relied on Build's record and the state machine's checks).

## Follow-ups
- Make check_repo_hygiene print a distinct final line when the denylist was skipped in CI, and treat CI=0/false as not CI.
- Harden the starter-keyword-driven tests: URL-encode SUB_SEARCH, assert the keyword is in the results rather than equal to them, and avoid keyword[:3] and the SUB2 import-time IndexError.
- Human ruling on real brand names in starter_rules.toml and the acceptance tests.
