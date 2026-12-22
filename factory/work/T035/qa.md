# QA Review — T035: Group a merchant's review cards into one and review them together

Task: T035
Run: RUN-2026-12-22-T035-QA
Commit reviewed: cc100101d88fed50ce52cb4021f53c295e6e2f45
Base: e5e645f36eb5e79f73b6be5c8a1a5db236465786

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was re-run here and passed (5/5: 2330 passed, 4 skipped, 19 screens). The skips are AT-089 (group Undo, T036) and three Docker tests, which need `SPEND_TRACKER_DOCKER_TESTS=1`. No T035 criterion depends on them.

## Acceptance Criteria Review

Task criteria:

| Criterion | Result | Evidence |
|---|---|---|
| AT-082 to AT-088 enabled and passing; AT-054 to AT-060 unedited | Met | The diff of `test_f05_review_groups.py` removes only skip decorators. `test_f05_anomalies.py` is unchanged. All pass. `acceptance.toml` marks AT-082 to AT-088 enabled. |
| Screens match the mockups; group card looks like the single card; rows stack on phones | Met | Built `review.png` and `review-phone.png` compared with the mockups. Group cards share the single card's frame, type, chips and controls. At 390 px they are one column with nothing overflowing. The mockups draw no group card. Other differences from the mockups (no Reviewed tab, no context lines) predate this task. |
| Save acts only on submitted open ids; none open is 404; later arrivals stay | Met | `queries.open_transactions`, `update_group`; unit and route tests. |
| A differing category is set on every member; blank leaves categories alone | Met | `update_group`, `rules.set_user_categories`; AT-083, AT-084, AT-086 and unit tests. |
| Note rules | Met | `note_included` handling in `_group.html` and the route; unit and route tests. |
| Refused save re-renders the group with message and typed values, changes nothing | Met | Route test (HTMX and plain) and browser test. Validation runs before any write. |
| Plain POST works; no inline script or style; logs carry no description, amount or merchant | Met | Route tests; the only new log line carries a count and a flag. |
| Integration tests for the route, in-place updates and a large group | Met | `test_review_group_routes.py`. See issue 7 on mixed members. |
| `factory/validate all` passes | Met | Re-run here. |

Plan criteria 1 to 15 were checked against the code. All are met in normal use. Criterion 14's reload note has a boundary gap that predates this task (issue 3).

Design and standards: the code follows ADR-009 and the plan. The route stays free of database queries, layer contracts are kept, and there is no migration and no `.github/` change. The one recorded difference is that `CardChanges` also carries the category choices.

## Correctness Pass Findings

All six were checked by reading the code. None was reproduced, since QA runs only the validate script.

| # | Finding | Resolution |
|---|---|---|
| 1 | Stale group card overwrites a category set elsewhere and learns a rule | Accurate. Spec question, not sent back (issue 1). The plan records the risk, ADR-009 sets a chosen category that differs from any member's, and `update_card` does the same on a stale single card. The PRD's Keep wording covers members that differ when the page is shown. Recorded in the decision log. |
| 2 | Single card lacks `data-swap-errors` | Confirmed, predates this task (issue 2). The task does not worsen it: the single form is unchanged and the group form has the attribute. |
| 3 | No reload note after reviewing all 50 cards one at a time with 51 open | Confirmed, predates this task (issue 3). The base code also built the snapshot from the database before each save. |
| 4 | Huge `category_id` gives a 500 | Confirmed by reading, predates this task, and the new route shares it (issue 4). |
| 5 | Snapshot ignores flags, so a chip can go stale | Confirmed, narrow, predates this task (issue 5). |
| 6 | A stale group card after a rename can show a card twice | Confirmed. The main-swap replacement card is new in this task (issue 6). |

## Issues

All are non-blocking.

1. **Low, spec question.** `src/spend_tracker/services/review.py:578`. A group page left open while one member is recategorised elsewhere posts the old shared category on Mark reviewed, reapplies it to all members and, unless unticked, learns the rule (the checkbox is hidden but ticked). Not blocking: it needs a second tab, it is an accepted risk in the plan, and it matches the single card.
2. **Low.** `src/spend_tracker/web/templates/review/_card.html:33`. With JavaScript, a refused save on a single card shows nothing. Not blocking: it predates this task and the plan leaves the single form as it is.
3. **Medium.** `src/spend_tracker/web/routes/review.py:225`. With more than 50 cards, reviewing every card on page 1 one at a time can leave a blank list with no reload note, because cards that moved up from page 2 are counted but were never rendered. The pager's Next link is not blanked, so it still leads back to the remaining cards, and the badge stays correct. Not blocking: it is a boundary case and behaves as it did before this task.
4. **Low.** `src/spend_tracker/web/routes/review.py:36`. A `category_id` beyond SQLite's integer range overflows and answers 500, on both save routes. Not blocking: it needs a hand-crafted request from the signed-in user and changes no data. It does fall short of the plan's decision that bad input gives no server error on the new route.
5. **Low.** `src/spend_tracker/services/review.py:439`. The card comparison looks at ids and categories, not flags, so a multi-reason card can keep a "Couldn't categorise" chip until reload when a rule for its existing category clears that flag. Not blocking: very narrow, and display only.
6. **Low.** `src/spend_tracker/services/review.py:475`. If a group's merchant is renamed elsewhere into another card's merchant and the old card is then saved, that card can appear twice until reload. Not blocking: it needs a second tab and a reload fixes it.
7. **Low.** `src/spend_tracker/services/review.py:584`. The equal statement count for large and small groups is tested with identical members only. Members that differ in which columns change can split the ORM's update batches. Not blocking: the save is still one request and one commit, with no per-row reads.

## Test Coverage Review

- The seven acceptance tests failed to run before the change (skipped) and cover listing, order, totals, paging, the group save, the rule, notes and Keep.
- Unit tests cover key variants, ordering ties, the page boundary, element id stability, the query count, overwrite and rule cases, note keep, replace and clear, refusals and logging.
- Route tests cover success over HTMX and plain, logged out, missing CSRF, bad ids, refusal, large groups and the in-place updates (removed, re-rendered, group turned single, empty and reload).
- Browser tests cover the rule offer and dot on a mixed group, the toast and badge, shrink to single, refusal and phone width, with console errors recorded.
- Updated older tests keep their intent: distinct merchants or a shared keyword rule replace the one-merchant twins. No active acceptance assertion was weakened, and no new test stands in for an internal interface.
- Not covered: issues 1, 3, 4, 5 and 6.

## Follow-ups

Candidate task, "Review card save edge cases":

- Add `data-swap-errors` to the single card's form (issue 2).
- Work out the reload and empty states from the cards actually on the page (issue 3).
- Bound `category_id` as `transaction_ids` already is (issue 4).
- Post the category shown at render time, so an unchanged picker never overwrites a newer choice (issue 1).

Issues 5 to 7 are not worth separate work.
