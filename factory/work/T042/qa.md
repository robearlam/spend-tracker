# QA Review — T042: Show hidden and Unhide

Task: T042
Run: RUN-2026-12-23-T042-QA
Base: e54b41d3f70c7e994ea62c1e5e776360faa28453

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` was rerun in this round and passed 5/5: 2520 tests passed, 16 skipped, 19 screens passed. The skips printed in the output are installer container tests, which need Docker and were not run here; no T042 criterion depends on them.

Not checked: how the hidden view looks. It has no mockup and no screenshot, and neither Build nor QA saw it rendered. For criterion 8, "rows are cards" rests on the template and the compiled CSS only.

## Acceptance Criteria Review

| # | Criterion (plan) | Result | Evidence |
|---|---|---|---|
| 1 | `Show hidden` link in every list state | Met | `index.html:20`, outside every condition; `test_the_list_always_links_to_the_hidden_view` (data, no match, empty month), `test_the_link_is_there_before_anything_is_imported`, AT-126 (everything hidden) |
| 2 | Hidden rows only, every month, newest first, 50 per page, page clamped, list filters ignored | Met | `hidden_page` and `count_hidden` use `HIDDEN`; `build_pagination` clamps; unit tests for order with a date tie, paging and clamping; `test_the_view_pages_and_ignores_the_list_filters` |
| 3 | Row content, date format, signs, Unhide form fields | Met | `hidden.html:40-67`; `test_rows_show_sign_tag_dash_date_and_an_unhide_form` uses MM/DD/YYYY |
| 4 | `No hidden transactions` when empty | Met | AT-127, `test_list_hidden_with_nothing_hidden_is_empty` |
| 5 | 303 to the hidden view and page, no `hx-*`, one press | Met | `transactions.py:352-362`; the two redirect tests and the form assertion |
| 6 | Counts everywhere again with category and note; Review only if unreviewed and flagged; no checks run | Met | `unhide_transactions` sets `hidden` only; AT-124, AT-125, AT-128, `test_a_row_categorised_by_a_rule_while_hidden_does_not_return_to_review` |
| 7 | 404 for unknown or visible, 403 without CSRF, login redirect | Met in normal use | Integration tests for each case. An id too large for SQLite is issue 1 |
| 8 | Phone width, cards, 44 px Unhide, way back | Met, with the visual check above not done | Browser test at 390 px: no sideways scrolling, button at least 44 x 44 px, `Back to transactions` visible, no console errors |
| 9 | README and CHANGELOG | Met | Both cover hiding, Show hidden and Unhide, and agree with PRD 004 |
| 10 | AT-124 to AT-128 pass, only skips removed | Met | The diff removes the five decorators, `PENDING` and the unused `pytest` import, as planned; no assertion changed |

Screens: `transactions.png` and `transactions-phone.png` were compared with their mockups because the list header changed. The link sits beside the title as planned, and the month picker keeps its place. The other differences come from the seeded data or predate this task.

The code follows the plan and ADR-011. The pagination macro keeps the list's markup unchanged. The diff has no workflow, migration or dependency changes. Build's edit to `plan.md` is logged as whitespace only; `plan.md` is untracked, so there was no earlier version to compare.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | Last phone card has no bottom border | Confirmed in the compiled CSS: `.last\:border-b-0:last-child` is more specific than `.max-md\:border`. Non-blocking, issue 2 |
| 2 | Identical accessible names on Unhide buttons | Confirmed. Non-blocking, issue 3 |
| 3 | An oversized id likely gives 500 instead of 404 | Confirmed by reading, not reproduced: the id reaches the SQLite query with no range check, and nothing in `src` handles `OverflowError`. Non-blocking, issue 1 |

## Issues

All non-blocking.

1. **Low.** `src/spend_tracker/web/routes/transactions.py:352`. `POST /transactions/99999999999999999999/unhide` should answer 404 but likely answers 500. Why it doesn't block: the app never produces such an id, the request needs a valid session and CSRF token, and nothing is changed. The hide route has the same gap from before this task.
2. **Low.** `src/spend_tracker/web/templates/transactions/hidden.html:41`. Below 768 px the last card has no bottom border. Why it doesn't block: it is cosmetic, and nothing is hidden or unusable. `transactions/index.html:92` has the same classes from before this task; in `transactions-phone.png` the card's shadow still closes its lower edge.
3. **Low.** `src/spend_tracker/web/templates/transactions/hidden.html:64`. Two hidden payments with the same description get the same button name. Recurring payments make this common. Why it doesn't block: the plan specifies this wording, and each button acts on its own row.

## Follow-ups

One candidate task, "Hidden view and list polish":

- Answer 404 for ids outside SQLite's integer range on the transaction routes, with a test (issue 1).
- Use `md:last:border-b-0` in both templates (issue 2).
- Add the date to the Unhide button's `aria-label` (issue 3). T041's QA suggested the same for the Hide buttons on Review group rows, so do them together.
- Add a screenshot of the hidden view, desktop and phone, so its look can be reviewed.

## Test Coverage Review

- Criteria 1 to 8 have tests that would fail without the change, apart from the card look in criterion 8. Criterion 9 was checked by reading.
- The new tests use the shared fixtures and builders and define no stand-ins for internal interfaces.
- `/transactions/hidden` was added to the cache header test.
- Gaps: no test for an oversized id (issue 1). The integration test for `page=99` checks only that a range is shown, but the unit test covers clamping. No test reads the CSV after an unhide; the export filters on the same `hidden` flag.
