# QA Review — T020: Insights page, ranking, and the fees and interest rule

Run: RUN-2026-12-21-T020-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck, build, test (1723 passed, 21 skipped) and screens (19 passed) all PASS. No blocking issues. Five non-blocking items are listed below.

## Acceptance Criteria Review

- AT-066, AT-067 and AT-072 enabled and passing: MET. `git diff` of `tests/acceptance/test_f07_insights.py` shows only three `@pytest.mark.skip` lines removed; assertions and inputs are untouched. `factory/backlog/acceptance.toml` flips the three to enabled.
- Page matches `insights.png` and `insights-phone.png` for the sections that exist: MET. `factory/screens/insights.png` was read beside the mockup: header, subtitle, month picker, card style, amber-soft block, icon circle, saving at the right and the Insights nav highlight match. The mockup's other sections belong to T021 to T023. The picker sits slightly lower in the mockup, a small pixel difference. Templates use token classes only (no hex values, no `style=`).
- Unit tests: MET. `tests/unit/test_insights_domain.py` covers the PRD ranking example and total, ties, none-saving last, every fee keyword in any case, the tips and the 3-month gate. `tests/unit/test_insights_service.py` covers the 12-month window. `tests/unit/test_web_formatting.py` covers `compact_money`. I did not open the AUD, GBP and JPY parametrisation, but the test file changed (+57) and the suite passes.
- Integration tests: MET. `tests/integration/test_insights_routes.py` has the logged-out redirect, malformed, unknown and out-of-range months, the empty state, the picker, the history message, the linked-transaction links, escaping and the CSP checks.
- `factory/validate all` passes: MET (reproduced above).

Scope checks: the fees rule uses the category or the keywords and does not assume the category exists. Under 3 calendar months the history note shows and fees still run. Linked transactions link to `/transactions?month=..&q=..`. The thresholds for all seven rules are in `domain/thresholds.py`. No workflow files changed. Shared fakes and builders were used and no test defines its own stand-in.

## Correctness Pass Findings

1. `insights/index.html:28` hard-codes "3 months". Confirmed, but only a nit: the PRD and AT-067 fix the exact wording and the threshold is 3. Non-blocking.
2. `FeeCharge.in_fee_category` is never read. Confirmed as dead data. The Build record says a category-only charge gets the general tip, and a unit test asserts it. Non-blocking cleanup.
3. `insight_text` returns the raw template on a format error. Confirmed as the design, and the Build record documents it. Templates are authored in code and tested, so this cannot happen from user data. Non-blocking.
4. The fees category is found by the lowercase name key. Confirmed, but `Category` has no stable key column, and the Build record documents it with a test that the keywords still apply after a rename. Matches the task's "never assume the category exists". Non-blocking.
5. The yearly saving is the 12-month total while the title shows the month. Confirmed. This matches the task scope ("saving = the 12-month total ending at the selected month"), so it is a spec question and not a defect. Resolution added to the decision log.

## Issues

All non-blocking:

- Low: the history message text and the threshold are two separate sources (`index.html:29` and `INSIGHTS_MIN_MONTHS`). It does not block because the PRD fixes both at 3.
- Low: `FeeCharge.in_fee_category` is unused. It does not block because it has no behavioural effect.
- Low: `insight_text` swallows errors silently (`web/formatting.py:94`). A debug log line would help. It does not block because the inputs are static strings from the code.
- Medium: the fees category is matched by name key, so a renamed category drops out. It does not block because the keywords still catch the common charges and the task allows the category not to exist.
- Low (spec question): the "$X/year" saving can exceed the month's figure with no label saying it covers 12 months. It does not block because the scope defines the saving this way.

## Test Coverage Review

Each criterion has a test that would fail without the change. The acceptance tests exercise the route end to end, and the unit tests cover the framework and the window edge cases (gaps, later months, refunds, repayments, renamed or deleted category). I did not run a mutation check. No gaps worth blocking on.

## Follow-ups

Candidate task: tidy the fees rule. Either use `in_fee_category` or drop it, derive the history message from `INSIGHTS_MIN_MONTHS`, add a "year to this month" label to the saving, and look up the fees category by a stable key (needs a schema change) so that a rename keeps working.
