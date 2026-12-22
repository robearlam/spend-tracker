# QA Review — T041: Hide, Hide all and Undo on the Review page

Task: T041
Run: RUN-2026-12-23-T041-QA
Base: ff6cb368c8f459f432e9563c9b76abf8ae841491

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` was rerun in this round and passed 5/5: 2493 tests passed, 21 skipped, 19 screens passed. The skips include Docker and installer tests, which were not run here; no T041 criterion depends on them.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Hide forms, their fields, none inside a save form, save forms unchanged | Met | `macros/hide.html`, `_card.html`, `_group.html`; the template diff only adds to the save form templates outside the form. `test_each_card_has_its_hide_forms_beside_its_save_form` |
| 2 | Routes declared first, 403 without CSRF, 303 to `/login` | Met | `web/routes/review.py:167-205`, above `/{transaction_id}`; `test_the_hide_routes_need_login`, `test_the_hide_routes_need_a_csrf_token` |
| 3 | HTMX answer: toast, swapped card, `HX-Trigger`, empty or reload state | Met in normal use | Route reuses `_render_reviewed`; integration tests for single, row, Hide all, empty and reload. Boundary cases in issues 1 and 2 |
| 4 | Other cards not re-rendered | Met | `card_changes` returns only cards whose members changed; the browser test keeps a typed note on another card |
| 5 | Toast wording, signed amounts, Undo form | Met | `_hidden_toast.html`, `hidden.hide_rows`; tests for single, refund and three rows with a refund |
| 6 | Undo unhides only those ids; `HX-Redirect` or 303 | Met | `hidden.unhide`, `unhide_transactions` (where `HIDDEN`); `test_undo_unhides_those_ids_only` |
| 7 | Plain post redirects to the page | Met | `test_a_plain_hide_redirects_to_the_page_it_came_from` |
| 8 | Stale, unknown and malformed ids skipped; none left is 404; second Undo 404 | Met | `test_hiding_nothing_visible_is_not_found`, `test_a_partly_stale_hide_all_reports_only_what_it_hid`, `test_undo_with_nothing_hidden_is_not_found` |
| 9 | Stale group save acts on visible members only | Met | `queries.open_transactions` filters on `VISIBLE`; integration test (see Test Coverage Review) |
| 10 | Only `hidden` changes | Met | Both updates set `hidden` only; unit and integration tests compare category, note, reviewed, flags and rules |
| 11 | Phone width, 44 px, tokens, no inline script or style | Met | Phone browser test; token classes only; `review-phone.png` read |
| 12 | AT-119 to AT-123 pass; AT-054 to AT-060 and AT-082 to AT-089 unedited | Met | The acceptance diff removes only the five skip decorators and `import pytest`; no other acceptance file changed; full suite passed |

Screens: `factory/screens/review.png` and `review-phone.png` were compared with the mockups. No mockup shows Hide controls. The new buttons sit where the plan puts them and use the secondary outline style. The other differences from the mockups are not from this task.

The Build deviation (row Hide forms precede the save form on group cards) is accepted. No form is nested, and Enter in the note field still submits the save form because it is that field's own form.

No workflow, migration or dependency changes.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | Two quick Hide presses in one group leave the second row on screen | Confirmed by reading the code and htmx 2.0.11; not run. Non-blocking, issue 1 |
| 2 | Hiding every card on a full page can leave a blank list with no reload note | Confirmed, predates this task. The page size is 50, not 25. Non-blocking, issue 2 |
| 3 | Undo from page 2 returns to page 1 | Spec question, not a defect: criterion 6 requires it. Issue 4, decision logged |
| 4 | Identical `aria-label`s on rows with the same description and amount | Confirmed. Non-blocking, issue 3 |

## Issues

All non-blocking.

1. **Medium.** `web/templates/macros/hide.html:5`. Each row form disables only its own button. If row B is pressed before row A's response arrives, A's response replaces the card that B's request targets.
   - B's main swap is silently dropped, so B stays on screen although hidden.
   - htmx also raises B's `HX-Trigger` on the detached form, so it does not reach the listener on `body`. The badge and "To review" count can stay one too high. The correctness pass did not mention this.
   - B's toast and Undo still arrive. Pressing Hide on B again gives the "no longer exists" error toast.
   - Why it doesn't block: it needs a second press within one request round trip, the stored state is right, and a reload fixes the page. The plan lists it as a risk.
2. **Medium.** `web/routes/review.py:278-279`. With more than 50 cards, hiding every card on page 1 one at a time leaves an empty list with no reload note, because cards moved up from page 2 are counted but were never rendered. The pager is left in place, so Next still leads to them, and the badge stays right. Why it doesn't block: it is a boundary case, and Mark reviewed has behaved this way since before this task (T035 QA, issue 3).
3. **Low.** `web/templates/review/_group.html:389`. Rows with the same description and amount get the same accessible name, for example three "Hide STREAMBOX.COM, $18.99" buttons on the design dataset. Adding the date would separate them, which the logged plan decision intended. Why it doesn't block: the wording is what the plan specifies, and each button still acts on its own row.
4. **Low, spec question.** `web/routes/review.py:205`. Undo after hiding on a later page returns to page 1, as criterion 6 says. Kept as built.
5. **Low.** `tests/integration/test_review_hide_routes.py`, `test_a_group_save_after_a_row_was_hidden_acts_on_the_rest`. It checks the hidden row and the 200 status, but not that the visible member received the note and was reviewed. Why it doesn't block: the code is correct (`open_transactions` filters on `VISIBLE`).
6. **Low.** `tests/acceptance/test_f05_hide_review.py` still defines the now unused `PENDING` constant. Why it doesn't block: cleanup only, and the plan allowed no other change to that file.

## Follow-ups

One candidate task, "Review card hide polish":

- Stop a second press in the same card while a hide is in flight (for example `hx-sync` on the card), with a browser test (issue 1).
- Show the reload note when no card the browser holds is left (issue 2, together with the Mark reviewed case).
- Add the date to each row button's `aria-label` (issue 3).
- Assert the visible member's note and reviewed state in the stale save test (issue 5).

## Test Coverage Review

- Each criterion has a test that would fail without the change. Unit tests cover `hide_rows` and `unhide`, integration tests cover both routes, and two browser tests cover reshaping, Undo and the phone width.
- AT-119 to AT-123 are enabled with their assertions unchanged.
- The new tests define no stand-ins for internal interfaces.
- `test_review_group_routes.py` needed no change.
- Gaps: no test for two overlapping hides (issue 1) or for clearing a full page one card at a time (issue 2), and the weak assertion in issue 5.
