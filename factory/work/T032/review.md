# QA Review — T032: Public repository hygiene before the first release

Run: RUN-2026-12-21-T032-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: 5/5 pass (lint with "Repository hygiene: clean", typecheck, build, test 2199 passed and 3 Docker skips, screens 19 passed). No blocking issue found.

## Acceptance Criteria Review

1. Search finds no real brand names outside the exceptions: Met with caveats. Build's survey (counts only, no names) is in build.md. The unit and integration tests are clean apart from `tests/unit/test_starter_rules.py` and two occurrences of one payment-processor prefix in `tests/unit/test_merchant.py`. The plan listed only the acceptance tests and `test_starter_rules.py` as exceptions, so the `test_merchant.py` prefix is an extra, disclosed one (see Issues, spec question). The frozen acceptance files still hold names, as the plan expected. No local `.hygiene-denylist` was available to me, so the search relies on Build's seed list.
2. Edited tests keep their meaning: Met. The diff changes merchant literals and values derived from them. The suite passes. Build deviated from the plan's synthetic `_starter(...)` approach by adding `tests/support/starter.py`, which reads shipped rules from the data. This is reasonable because the rules service loads the shipped file with no injection point. Decision recorded by Build.
3. Hygiene script warning: Met. `denylist_warning(env, denylist_exists)` returns a generic warning when `CI` is truthy and the denylist is missing. `main()` prints it to stderr and still exits 0. The script holds no names. `tests/unit/test_check_repo_hygiene.py` covers the CI x denylist table, `main()` exit 0 with stderr output, silence locally, and `problems_in` still flagging a listed term.
4. `RELEASING.md` step: Met. The "Before you release" section names the local git-ignored `.hygiene-denylist`, one term per line, never committed, and the exact command.
5. Starter file report: Met. build.md states the file contains real merchant names and is unchanged, pending the human ruling.
6. Lint and all: Met. Reproduced above.

## Correctness Pass Findings

1. `scripts/check_repo_hygiene.py:74`, CI set with no denylist still prints "Repository hygiene: clean": Confirmed, but not a defect. The task asks for a warning on stderr that never fails. The clean line is accurate for what was checked, and the RELEASING text explains it. Non-blocking nit.
2. `env.get("CI")` is truthy for "false" or "0": Confirmed, and harmless. It only adds a stderr line locally, and CI systems set `CI=true`. Non-blocking nit.
3. `SUB_SEARCH` is not URL-encoded: Confirmed in theory. The first shipped subscriptions keyword is a single word, and the tests pass. It would only break if the data changed. Non-blocking.
4. The search test expects exactly `[SUB.keyword]`: Confirmed in theory and has the same data-coupling cause. It passes against the shipped data. Non-blocking.
5. `SUB.keyword[:3]` and `SUB2 = starter("subscriptions", 1)`: Confirmed as data coupling. The `IndexError` at import fails loudly, which build.md records as intended. The file has more than one subscriptions rule today. Non-blocking.

Findings 3 to 5 share one cause: the tests are coupled to the shipped starter data. That is a deliberate trade-off, not a defect.

## Issues

1. Spec question, non-blocking (Low): the remaining real names in acceptance tests, `test_starter_rules.py`, `starter_rules.toml` and one payment-processor prefix in `test_merchant.py` stay. The first three are plan-sanctioned. The processor prefix was not listed in the plan, but the merchant normaliser strips it, so the test needs it as input. Resolution is in the decision log. The human ruling on the starter file and PRD examples is still open.
2. Low, non-blocking: the data-coupled helpers in `tests/support/starter.py` and their callers (findings 3 to 5) could be made less brittle with `urllib.parse.quote`, and by asserting on a row subset instead of exact equality. Cosmetic until the starter data changes.
3. Low, non-blocking: `denylist_warning` treats any non-empty `CI` as set, including "0" and "false". Cosmetic.

## Test Coverage Review

- The new hygiene tests would fail without the change, because the warning function and its `main()` wiring are new.
- The edited unit and integration tests still run against the same behaviour: starter versus learned precedence, whole word, longest keyword, disabled starter. All pass.
- `tests/acceptance/` is untouched in the diff (not in `--stat`), so no active assertion was weakened. No workflow files changed. No new acceptance test defines its own stand-in.
- Not checked: the Docker tests (skipped without `SPEND_TRACKER_DOCKER_TESTS=1`). No criterion of this task depends on them.

## Follow-ups

Candidate follow-up task: make the starter-coupled tests robust, by URL-encoding `SUB_SEARCH` and relaxing exact-list assertions. Then, once the human rules on the starter file and PRD examples, replace the remaining real names in the acceptance tests, `test_starter_rules.py` and the processor-prefix test.
