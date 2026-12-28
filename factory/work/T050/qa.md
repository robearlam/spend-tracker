# QA Review — T050: Reporting page with timeframe, comparison and category

Task: T050
Run: RUN-2026-12-28-T050-QA
Date: 2026-12-28
Reviewed: 7263158094d427bb748520de68d181a5e9873325..HEAD (3f20d8a)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun here and passed 5/5 (test: 2917 passed, 37 skipped; screens: 21 passed), matching the build record. No T050 acceptance test is among the skips.

Part of criterion 10 was not checked by eye: dark mode, the icon sidebar, the phone drawer, the custom range view and the category dot. Those rest on reading the code (see Screens).

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Login needed, reads only, opens on the latest month with data | Met | AT-158, AT-162 (303 to `/login`). The service only selects and never commits |
| 2 | Timeframe addresses behave as on Transactions | Met | Calls the shared `resolve_timeframe` and `timeframe_picker`, neither changed. AT-159 to AT-161 |
| 3 | Category carried by every link, arrow and form; unusable means All | Met | `test_the_category_is_carried_by_every_link_and_form`; `test_an_unusable_category_means_all_categories` (`abc`, `999`, empty, 40 digits) |
| 4 | `report-total` is only the amount, purchases minus refunds, no repayments or hidden rows | Met | `spend_and_count` filters on type and `VISIBLE`. AT-164, service tests, seven new entries in the hidden equivalence test |
| 5 | `report-change` wording, naming and percentage rule | Met | The sentence is one text node. AT-158, AT-160 and AT-163 cover `up`; route tests give the exact text for `down`, `no change` and a negative previous amount |
| 6 | `No earlier data to compare` before the first data or year 1; neither element for All time | Met | `before.end > first` matches ADR-014, with `first` taken over all categories. AT-159, unit tests, `test_all_time_has_no_comparison_elements` |
| 7 | No spending: message shown, total and comparison stay | Met | AT-165, `test_a_timeframe_without_spending_keeps_the_total_card` |
| 8 | No transactions: header and empty state only, linking to `/import` | Met | AT-165; the template puts the picker and category form behind `if timeframe` and the total card in the other branch |
| 9 | Menu place, icon, `aria-current`; only a month is carried | Met | AT-162, the two `carried_to_the_other` route tests, and `nav.html` |
| 10 | Usable at 1440 and 390 px, light and dark, CSP safe; eight items fit | Met by screenshots and code; part not checked by eye | See Screens |
| 11 | CHANGELOG and README describe the page | Met | Both read; the text matches the behaviour |

**Screens.** The page has no mockup. `factory/screens/reporting.png` and `reporting-phone.png` were read against design standard section 8 and the existing components. Header, picker, arrows, category select and total card line up at both widths, and the eight items fit the desktop sidebar. The seeded month nets to `−$3.01`, down 102%; the arithmetic is right for that data.

Not checked by eye, because the allowed commands render only the light, month, All categories view:

- **Dark mode:** the template uses only token classes, which swap in `tokens.css`.
- **Icon sidebar and phone drawer:** the new item goes through the same `nav` loop as the others, at 36 px or 44 px high.
- **Custom range view:** this is the shared macro, already used on Transactions.
- **Category dot:** same markup as the `category_select` macro; the classes are in the built CSS.

**Design and contract.** The code follows the plan and ADR-014, and the import contracts pass. The diff touches no CI, dependency, migration or shared fake file. In `test_f12_reporting.py` only the eight skip decorators and the unused `import pytest` were removed; no assertion changed. No test defines a stand-in of an internal interface. The All time performance test with 20,000 transactions belongs to T053.

## Correctness Pass Findings

1. **`reporting/index.html:23`, dot drawn over the sticky header: confirmed by reading, non-blocking.** The header (`frame.html:11`) and the dot are both `z-10`, no ancestor of the dot in the templates sets a stacking context, and the dot comes later, so it paints on top. See issue 1.
2. **`services/reporting.py:66`, all rows hidden shows "No transactions yet": spec question, no change.** The behaviour is as described, but ADR-011 says a database with only hidden rows "behaves as if empty" and requires **Show hidden** on the Transactions list's empty state only. PRD 006 leaves hidden transactions out of Reporting. Resolution added to the decision log. See issue 2.

## Issues

Blocking: none.

Non-blocking:

1. **Low — The category dot can show over the phone top bar while scrolling.** `src/spend_tracker/web/templates/reporting/index.html:23`. It needs a phone width, a chosen category and a page long enough to scroll. Does not block: it is cosmetic, brief and blocks no control (`pointer-events-none`). The Transactions search icon has the same overlap. The page gets longer in T051 to T053, so it will be easier to see then.
2. **Low — Spec question: the empty state does not mention hidden rows.** `src/spend_tracker/services/reporting.py:66`. Does not block: it follows ADR-011 (finding 2 above).
3. **Low — No browser test for this page.** No test changes the category select in a browser, checks the dot, or loads the page in dark mode, at tablet width or with the drawer open. Does not block: the autosubmit script is shared and browser-tested on Transactions, and the form's fields are tested over HTTP.

## Test Coverage Review

- Every criterion with behaviour (1 to 9) has a test that would fail without the change; the route did not exist before.
- `comparison_period` is tested across a year end, a leap February, 1-day and 10-day ranges, and year 1. `whole_percent` is tested for halves, negatives, zero and a negative base.
- The rule that data in another category counts as earlier data has its own service test.
- Criterion 10 is covered by the two screenshots only (issue 3). The dot and the `noscript` Apply button have no test and were checked by reading. Criterion 11 was read.

## Follow-ups

One candidate task, which could join T051 to T053:

- Stop the overlap on phones: `isolate` on the wrapper of the Reporting dot and of the Transactions search icon, or a higher layer for the header that stays below the drawer and toasts.
- Add a Reporting browser test: choose a category, then check the address, the dot and that there are no console errors, in light and dark, at phone and tablet width.
- Still open from the T049 review: a test that the Transactions range form keeps the category.
