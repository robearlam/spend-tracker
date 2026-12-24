# QA Review — T046: Select rows and assign a category in bulk

Task: T046
Run: RUN-2026-12-24-T046-QA
Date: 2026-12-24
Reviewed: ad3cd2d569bdf1da02f809bb55adfab581c25c0f..HEAD (91e076c)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun here and passed 5/5 (test: 2712 passed, 32 skipped; screens: 19 passed). The skips include the Docker and installer tests, which were not run; no T046 criterion depends on them.

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | One form with the listed hidden inputs | Met | `transactions/index.html` `#bulk-form`; `test_the_form_says_what_is_listed` (month, all time, custom range with filters), second-page test |
| 2 | Row checkboxes and one header checkbox | Met | Template; AT-153; phone browser test |
| 3 | Bar with count, `bulk_category`, Apply, Clear; hidden until ticked with JS, shown without | Met | `syncBulk`; the server renders the bar without `hidden`; AT-153 |
| 4 | Select all N matching, untick returns to the page's ticks, Clear | Met | AT-154; `test_unticking_after_select_all_matching_...` |
| 5 | Category set as the user's choice; repayments skipped; no rule; `reviewed` unchanged; flags cleared; one commit | Met | `services/bulk.py` `assign_category`; `test_ticked_rows_get_the_category_and_nothing_else_changes`; AT-149, AT-150 |
| 6 | All matching covers exactly the visible matches, across pages | Met | `matching_rows` uses the list's own `_conditions`; unit test with 60 rows and outsiders; hidden equivalence test |
| 7 | Unknown, hidden or unusable input, or a changed count, changes nothing and says so | Met | `_resolve`; table-driven refusal tests; AT-151; route test for the message |
| 8 | No selection or no category: nothing changes, no message | Met | `test_nothing_selected_or_chosen_goes_back_without_a_message`, unit tests |
| 9 | 303 to a same-site `next`; same timeframe and filters; message parameters not carried on | Met | Route tests including custom range; `current_url` and `Links` do not include them |
| 10 | CSRF and login; quick at about 20,000 rows | Met | 403 and login-redirect tests; 20,000-row test under 2 s |
| 11 | Phone 44 px checkbox above the card tap area; light and dark; no CSP errors | Met | `test_the_phone_ticks_rows_without_opening_the_drawer` in both schemes; screenshots |
| 12 | CHANGELOG line | Met | Unreleased, Added |

**Screens.** `factory/screens/transactions.png` and `transactions-phone.png` were read beside their mockups. The differences from this task are the checkbox column and the phone's Select all line, which have no mockup (design standard section 7). Other differences (timeframe picker, data) come from earlier tasks or seeding. The ticked bar and message were checked from the build's temporary screenshots (desktop light, phone dark, message dark).

**Design and contract.** The implementation follows the plan and ADR-013. In `tests/acceptance/test_f08_bulk_changes.py` only the four `PENDING_CATEGORY` skip decorators were removed; no assertion changed, and the delete tests stay skipped for T047. No `.github/` file is in the diff. New tests define no stand-in of an internal interface.

**Build's `to` collision.** Confirmed as handled: the list route takes the last `to` as the category only when `bulk=moved`, and the custom-range case is covered by a route test. It is already in the decision log.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | Apply with no category reloads silently and loses the ticks; Enter on a row box does the same | Confirmed by reading. The server behaviour (nothing changes, no message) is what the plan and ADR-013 ask for; losing the ticks is a usability fault that can be fixed in the browser. Issue 1; decision logged |
| 2 | The bar appearing shifts the rows down; it is not sticky | Confirmed by reading (the bar is in normal flow and unhidden on first tick), not observed in a browser. The bar above the table is the specified layout. Issue 2 |
| 3 | The message stays in the URL and shows again on reload | Confirmed. It follows from ADR-013's redirect parameters; nothing is applied twice. Issue 3; decision logged |
| 4 | Select all matching hides itself while focused | Confirmed by reading. Issue 4 |
| 5 | The server-rendered message is likely not announced; the count has no live region | Confirmed by reading; not tested with a screen reader. Issue 5 |
| 6 | The message writes 20000 while the button and summary write 20,000 | Confirmed (`BulkNotice.message`). Issue 6 |
| 7 | `colspan="6"class=` and a lost space in an `app.js` comment | Confirmed, both cosmetic. Issue 7 |
| 8 | `PENDING_CATEGORY` is unused | Rejected: the frozen-test rule lets the delivering task delete the skip decorators only, and lint passes |

## Issues

All are non-blocking.

1. **Medium — Apply or Enter with no category loses the selection without a word.** `web/templates/transactions/index.html:122`. Ticking rows, or Select all matching, then pressing Apply before choosing a category posts no `bulk_category`; the route redirects and every tick is gone. Does not block: nothing is changed, criterion 8 asks for exactly this server answer, and the user only has to tick again.
2. **Medium — Rows move under the pointer on the first tick.** `index.html:119`. The bar appears above the list, so at the top of the page the rows shift down by about its height; a quick second click can land on another row. Ticking far down a page also leaves the count and Apply out of view. Does not block: the ticks are visible, nothing changes until Apply, and the bar's place above the table is as designed.
3. **Low — The result message repeats on reload or on returning to the address.** `web/routes/transactions.py:104`. Does not block: follows ADR-013 and changes no data.
4. **Low — Keyboard focus is lost after Select all N matching.** `static/js/app.js`, `syncBulk`. Does not block: the selection is made and the count updates.
5. **Low — The message and the count are probably not announced to screen readers.** `index.html:14`, `index.html:120`. Does not block: both are readable on the page.
6. **Low — Counts in the message have no thousands separator.** `web/routes/transactions.py:97`. Does not block: cosmetic, and only from 1,000 rows.
7. **Low — Missing spaces** in `index.html:167` (`colspan="6"class=`) and the `app.js` password-hint comment. Does not block: browsers read the attribute correctly.

## Test Coverage Review

Each criterion has a test that would fail without the change: unit tests for the service (what changes, what is refused, what is covered), route tests for the form, redirect, message, CSRF, login and the 20,000-row timing, the hidden-rows equivalence test, and browser tests for ticking, Select all matching, Clear and the phone. The five acceptance tests (AT-149 to AT-151, AT-153, AT-154) are enabled and pass.

Small gaps, none blocking: no test asserts that the server renders the bar visible (the no-JavaScript case), and none covers the server-rendered message fading or the `pageshow` re-sync.

## Follow-ups

One candidate follow-up task, "Bulk bar polish" (T047 touches the same bar and could take it):

- Keep the selection when no category is chosen, for example by requiring the choice in the browser. T047's Delete button must then skip that check (`formnovalidate`).
- Stop the rows jumping when the bar appears, and keep the bar in reach on long pages.
- Move focus to the count or Clear after Select all matching, and announce the count and result message.
- Format the message counts with separators and add the two missing spaces.
- Optionally remove the message parameters from the address once shown.
