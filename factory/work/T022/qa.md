# QA Review — T022: Subscriptions audit, price rises and the ranked page

Task: T022
Run: RUN-2026-12-21-T022-QA
Base: ed7b425a82eb637cdc9dad4230b8fca42b16ba2c

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` reproduced: PASS 5/5 (lint, typecheck, build, test 1822 passed / 15 skipped, screens 19 passed). Two of the correctness findings are real but non-blocking edge cases or plan-defined behaviour.

## Acceptance Criteria Review

- AT-062, AT-063, AT-064, AT-070 enabled by deleting the four skip decorators only (diff of `tests/acceptance/test_f07_insights.py` shows nothing else changed). All pass. Met.
- Recurring definition (3 of 4 months, 10% band, selected-month charge required): `recurring_run`, `find_subscription` in `domain/recurring.py`. Unit tests cover it. Met.
- Tolerance 16.99 with 18.69 in, 18.70 out: `within_band` integer arithmetic `(2*low*pct+100)//200`. Met.
- Audit entry, no saving, title and detail: `subscriptions_recommendations`; screenshot shows `6 recurring payments cost $190.37/month` and `$2,284.44/year in total · ...`. Met.
- Monthly = selected-month charge, annual = x12 integer: `find_subscription`. Met.
- Category call-out (2+ in a non-Other category): screenshot shows `You have 4 recurring payments in Subscriptions costing $785.64/year`. Met.
- New this quarter tag and entry (no second entry inside a call-out): in the service and domain tests. Met.
- Price rise (`went up $2.00/month`, `$24/year`, 12-month window): screenshot shows `BRIGHTBOOKS ONLINE went up $2.00/month`, `$24/year`. Met.
- Rules run with under 3 months of data; the history note is kept: `_subscription_items` is called outside the `ready` gate. Met.
- Recurring and Price rises cards, `subscription-row` test ids, empty lines: `_recurring.html`, `_price_rises.html`. Compared `factory/screens/insights.png` with `factory/design/screens/insights.png`: columns, chips, totals and price-rise table match. The Budgets card is absent (T023, as planned). Met.
- Performance under 1 s for 5,000 rows: `test_insights_performance.py` passes. Met.
- No change to `.github/workflows/`. Earlier acceptance tests: the only change to an acceptance file is the removed decorators. Existing unit and integration history tests were adjusted to ignore `subscriptions` and `price_rise` entries. This is a fixture consequence, not a weakened acceptance assertion.

## Correctness Pass Findings

1. Yearly total double counts (services/insights.py:582, in `total_saving`). Confirmed as real, but not blocking. The screenshot shows it: BRIGHTBOOKS ONLINE is inside the $785.64 call-out (its $227.88 a year) and also has its own $24/year price-rise entry, so the $911.82 headline counts that merchant twice. The plan defines each saving independently (call-out = cancel all, price rise = increase x 12). The plan's "nothing counted twice" rule covers only the audit, call-out and new entries. AT-070 only requires that the total equals the sum of the listed savings, and that holds. It is an overlap of estimates, not a break of a criterion. Recorded as a spec question and a follow-up, with a decision-log entry.
2. `find_subscription` does not check that the selected month's charge belongs to the run (domain/recurring.py:368). Confirmed in behaviour: 10.00 for 3 months then a one-off 300.00 lists a 300.00/month subscription. The code matches the plan's design, which requires "a run and a charge in the selected month" and a cost equal to that month's charge. Requiring membership would hide a price rise that lands in the selected month, which AT-064 depends on. The scenario is an edge case (a large one-off at a recurring merchant), so non-blocking. Follow-up.
3. Recurring card drops lines whose `category_id` is not in `categories` (services/insights.py:595). Rejected as a practical defect. `category_id` is a foreign key to `category`, and `categories` is loaded from the whole table, so the filter never fires. It only satisfies the type checker. Cosmetic.
4. `find_price_rise` flags any larger charge following a recurring run, including a one-off (domain/recurring.py:394). Confirmed, and it is the plan's stated design and risk ("any positive rise counts"). The rise is also reported only while the selected month is still above the old level, and only for merchants charged in the selected month, which limits the false positives. Non-blocking, with a threshold left for a later task. It overlaps with finding 2.

## Issues

1. Medium, non-blocking: the headline total can count a merchant's cost twice (call-out or new-subscription saving plus a price-rise saving). It doesn't block because the plan defines the savings this way and AT-070 passes.
2. Low, non-blocking: a one-off larger charge at a recurring merchant is listed as the subscription's monthly cost and as a price rise (findings 2 and 4). It doesn't block because it is an edge case, and the plan's design needs the behaviour for a rise in the selected month.
3. Low, non-blocking: the `if sub.category_id in categories` filter in `_subscription_items` is dead, and the audit and card counts can't diverge in practice. It's a cleanup.

### Follow-ups

Candidate follow-up task: tighten the subscription rules. (a) Make a price-rise saving exclude a merchant already inside a call-out or new entry, or net the overlap out of `total_saving`. (b) Treat a selected-month charge as a price rise only when it persists or is within a plausible band, and don't treat a lone spike as the monthly cost (for example, cost = the run's latest charge unless the new level repeats). (c) Remove the dead category filter.

## Test Coverage Review

- Unit tests in `test_recurring.py` (55), `test_insights_domain.py` and `test_insights_service.py` cover the boundaries (18.69 / 18.70, 3 of 4 months, new-quarter edge, window edge at 11 and 13 months back, singular and plural, Other never called out, ranking with total equal to the sum).
- Integration tests cover the page rows, the price rise card, the unauthenticated redirect and the 5,000-row performance case.
- Each enabled acceptance test would fail without the change, since the entries are produced by the new rules.
- No new test defines its own stand-in of an internal interface; the tests use `db_session`, builders and the site helper.
- Gaps: no test pins the one-off-spike behaviour (findings 2 and 4) or the price-rise and call-out overlap in the total. Both are acceptable while undecided.
- Checks not run: none. `factory/validate all` was run in full.
