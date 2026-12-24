# QA Review — T047: Delete from a row, and delete many at once

Task: T047
Run: RUN-2026-12-24-T047-QA
Date: 2026-12-24
Reviewed: a076f8a8ea9346abff1661563ec2fa171d9cbe5d..HEAD (aae6944)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun here and passed 5/5 (test: 2862 passed, 16 skipped; screens: 19 passed). The skips include the Docker and installer tests, which were not run; no T047 criterion depends on them.

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Every row, repayments included, has one `row-delete` link with the encoded `next` and `data-dialog-open` | Met | `transactions/index.html`; `test_every_row_links_to_its_delete_question_and_back` (month, custom range, page 2 with filters) |
| 2 | At 390 px at least 44 x 44 px, no overlap with the edit link's box, a tap opens the question, no sideways scroll | Met | `test_the_phone_row_delete_button_opens_the_question_not_the_drawer`; `transactions-phone.png` |
| 3 | The existing question; Cancel changes nothing; Delete returns to the same timeframe, filters and page, or the new last page | Met | AT-146, AT-147, AT-148; `test_deleting_the_only_row_of_the_last_page_lands_on_the_first`. See issue 1 for an emptied period |
| 4 | Bulk question with the given wording, dialog or page, Cancel to `next`, selection as hidden inputs, asking changes nothing | Met | `test_asking_shows_the_question_and_deletes_nothing` (both forms), all-matching test, AT-152, AT-155 |
| 5 | Exactly the selection, repayments included, one commit, hidden never touched | Met | `delete_selected` with `_resolve` and `delete_visible`; unit tests with rollback, 60 rows and outsiders |
| 6 | Unknown, hidden, unusable or changed-count selections delete nothing at both steps, with the message | Met | Shared refusal table run against `count_selected` and `delete_selected`; stale route tests over HTMX and plain forms. See issue 2 |
| 7 | Same timeframe and filters, nothing ticked, message with the count, message parameters in no link | Met | Route tests for month, custom range and last page; bulk browser test. See issue 1 |
| 8 | CSRF, login, plain forms, count-only logs | Met | 403, login redirect, unsafe `next` and log tests; `delete_selected` logs the number only |
| 9 | AT-146 to AT-148, AT-152, AT-155 enabled and passing; earlier tests unedited | Met | Only skip decorators, their unused constants and one unused import were removed; `acceptance.toml` flags set; full suite passed |

**Screens.** `factory/screens/transactions.png` and `transactions-phone.png` were read beside their mockups. This task's only visible addition there is the row delete button, which has no mockup; it uses the existing icon-button style, sits after the pencil on desktop and under the amount on phones. Other differences come from earlier tasks or seeded data. The screenshots do not show the bulk bar's Delete button or the question, so those were checked from the templates (token classes, design standard sections 1 and 7) and browser tests, not visually. The table was not viewed between 768 and 1023 px.

**Design and contract.** The implementation follows the plan and ADR-013. No `.github/` file, data model or JavaScript change. New tests define no stand-in of an internal interface. The replaced `bulk=deleted&n=1` case is as planned, and the refusal table moved to `REFUSED` with its cases unchanged.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | Emptying the newest or oldest month moves the list to another month | Confirmed by reading `clamp_month` and `clamp_period` (weeks and years too; custom range is not clamped). It reads against "same timeframe" but follows ADR-013's fallback and the plan's Risks. Spec question, issue 1; decision logged |
| 2 | Select all matching then Delete compares only the count | Confirmed by reading `_resolve`; not run. ADR-013 fixes the count check and the plan accepts the risk. Spec question, issue 2; decision logged |
| 3 | No double-submit guard on the single-row delete form | Confirmed by reading: `_delete_form.html` is a plain form and `delete_save` answers 404 for a missing row; the browser outcome of a double click was not reproduced. The form and route predate the task, which puts them out of scope. Issue 3 |
| 4 | The message writes 20000 while the question writes 20,000 | Confirmed (`BulkNotice.message`). Issue 4 |

## Issues

All are non-blocking.

1. **Medium (spec question) — Deleting all of the newest or oldest period shows a different one.** `services/transactions.py:201` and `:208`. With October and November data, deleting every November row (in bulk, or the last one from its row) lands on `?month=2026-11` listing October, under the heading October 2026, with the message still shown. Does not block: it is the recorded fallback (ADR-013), the heading names what is listed, nothing is ticked, and any further delete asks first.
2. **Low (spec question) — All matching can delete a row that was never listed.** `services/bulk.py:90`. If one matching row is deleted and another imported after the list was shown, the count still agrees. Does not block: ADR-013 specifies the count check, and it takes a second tab or an import in between in a single-user app.
3. **Low — A double click on the single-row Delete can end on a 404.** `web/templates/transactions/_delete_form.html:4`. Does not block: the row is deleted as asked, and the behaviour predates this task.
4. **Low — The deleted message has no thousands separator.** `web/routes/transactions.py:99`. Does not block: cosmetic, only from 1,000 rows, and the same as the moved message.
5. **Low (spec question) — For one transaction the question's second line stays plural.** `_bulk_delete_form.html:18` reads "Importing their statements again brings them back." under "Delete 1 transaction?". The Plan stage's decision log gives a singular line; the PRD, ADR-013 and the plan's criterion 4 give the plural one. Does not block: the meaning is clear; decision logged to keep it as built.

## Test Coverage Review

Each criterion has a test that would fail without the change: unit tests for counting, deleting, refusal and coverage; route tests for both new routes (dialog and page, hidden fields, message, stale, CSRF, login, logs, the 20,000-row timing); route tests for the row links; browser tests for the bulk delete and the phone row button. The five acceptance tests are enabled and pass.

Small gaps, none blocking: no test covers deleting a whole newest or oldest period (issue 1), or the second line of the singular question.

## Follow-ups

One candidate follow-up task, "Delete polish" (it can join the open "Bulk bar polish" candidate from T046):

- Decide whether an emptied week, month or year should stay shown, empty, after a delete.
- Stop a second submit of the single-row delete form.
- Format the counts in both result messages with thousands separators.
- Optionally use a singular second line when one transaction is being deleted.
