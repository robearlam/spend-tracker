# QA Review — T044: Delete on the Review page's cards

Task: T044
Run: RUN-2026-12-24-T044-QA
Date: 2026-12-24
Base: eeaf2b3bc6390f1084779da2474852c0585ffe23

## Verdict

Pass With Minor Issues

`factory/validate all` was rerun here: PASS 5/5 (test: 2784 passed, 21 skipped; screens: 19 passed). The installer tests that need Docker did not run; no criterion of this task depends on them.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| Delete and Delete all forms on the cards, siblings of the save form, posting `csrf_token`, `transaction_ids`, `page` | Met | `_card.html`, `_group.html`, `macros/delete.html`; `test_each_card_has_its_delete_forms` also checks that no form is nested |
| Question as a dialog or a page, both wordings, Cancel and Delete, asking and cancelling change nothing | Met | `review_delete_ask`, `_delete_form.html`; route tests for one and several ids; AT-134, AT-139 |
| Routes declared before `/review/{transaction_id}`, CSRF, login, stale ids skipped, none left is 404 | Met | `routes/review.py` (both routes above `review_save`); 404, 403 and redirect tests; `test_the_question_drops_stale_ids` |
| After confirming: dialog closes, card or row leaves, single card left, counts fall, toast with no Undo; redirect without JavaScript | Met for a current page; see issue 1 for a stale one | AT-133, AT-135, AT-136, AT-139; `test_deleting_one_row_of_a_group_reshapes_it_in_place` |
| Permanent, flags go with it, no rule or check, re-import brings it back | Met | `delete_visible` and the FK cascade; `delete_rows` calls no rule or sweep; AT-133, AT-137 |
| Deleting before the next load never skips or repeats a card | Met | AT-138; `card_changes` is reused unchanged |
| Design standard, phone width, light and dark, no CSP errors | Met | Dark 390 px browser test (targets at least 44 x 44, no horizontal scroll, console clean); `factory/screens/review.png` and `review-phone.png` viewed (light). No mockup exists for these controls. |
| AT-133 to AT-139 enabled and passing; earlier review tests unedited | Met | The acceptance diff only removes the seven `skip` decorators; `acceptance.toml` enables the same seven; no earlier test assertion changed |

`.github/` is not in the task's diff. The `CHANGELOG.md` line is present.

## Correctness Pass Findings

1. **`_delete_form.html` computed `hx-target` — confirmed, Medium, non-blocking (issue 1).** `delete_question` names the merchant's card as the database has it now. If the card on screen has since crossed between single and group, the target id is not on the page and HTMX does not send the POST. Confirmed by reading the code; not reproduced in a browser. The plan lists this under Risks.
2. **Focus falls to the body after a successful delete — confirmed, Low, non-blocking (issue 2).** The opener is inside the replaced card, so `isConnected` is false in the dialog's `close` handler.
3. **Missing space in two template comments — confirmed, Low, non-blocking (issue 3).** `form.`item`` in `_card.html` and `forms.No form` in `_group.html`.

## Issues

### 1. Medium, non-blocking: confirming from a stale card does nothing

`src/spend_tracker/web/templates/review/_delete_form.html:6`, with `services/review.py` `delete_question`.

- A tab shows a group of two. One row is reviewed, hidden or deleted elsewhere. **Delete all**, or Delete on the other row, asks correctly, but the confirm button targets `#review-card-<id>`, which the page lacks.
- A tab shows a single card. An import elsewhere adds a second open payment from that merchant. The confirm button targets `#review-group-<hash>`.
- In both cases nothing is sent, the dialog stays open and no message appears. Hide, which targets the closest card, still works there.

Why it does not block: it needs the data to change from another tab or device while this page is open, and the merchant's open count to cross between one and two. No path within a single tab was found, because every save re-renders the cards it changed. Nothing is deleted or lost, Cancel changes nothing, a reload recovers, and the server and no-JavaScript paths skip stale ids correctly.

Suggested fix: target the card that holds the opening button (for example, `app.js` keeps that card and uses it as the swap target), which keeps the posted fields unchanged. Add a browser test that changes the data between page load and Delete.

### 2. Low, non-blocking: focus is lost after a successful delete

`src/spend_tracker/web/static/js/app.js:382`. A keyboard user starts again from the top of the document. It does not block because the criterion on focus covers Cancel and Esc only, which work, and Hide behaves the same way today.

### 3. Low, non-blocking: two template comments lost a space

`review/_card.html:7` and `review/_group.html:14`. Comments only; nothing is rendered.

## Test Coverage Review

- Every criterion has a test that would fail without the change: unit tests for `delete_visible` (hidden and unknown ids, more than one chunk), `delete_question` and `delete_rows`; route tests for both routes, with and without HTMX; browser tests for in-place update, Cancel and Esc focus, the 404 close and the phone layout; AT-133 to AT-139.
- No new test defines its own subclass or stand-in of an internal interface.
- Gap: no test confirms a delete from a card that no longer matches the database (issue 1). The route test of the question checks the target only against current data.

## Follow-ups

One candidate task, "Tidy Delete on Review":

- Make the dialog's Delete work from a stale card, with a browser test (issue 1).
- After a delete or hide, move focus to a sensible place such as the next card (issue 2).
- Restore the two spaces in the template comments (issue 3).
