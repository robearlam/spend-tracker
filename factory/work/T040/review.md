# QA Review — T040: Hidden transactions are counted nowhere, with Hide in the edit drawer

Task: T040
Run: RUN-2026-12-23-T040-QA
Commit reviewed: f6008fd
Base: 629a6b14d04e2735ae3053f27de893294784ddf9

## Verdict

Pass With Minor Issues

No blocking issue was found. There are three Low issues: a double click on Hide can end on a 404 page, the import-done wording after hiding, and one filter no test would miss.

`factory/validate all` was re-run here and passed 5/5 (2450 passed, 26 skipped, 19 screens). The skips shown in the output are Proxmox installer tests that need Docker; no T040 criterion depends on them.

## Acceptance Criteria Review

Criteria are numbered as in the task plan, which covers the task file's eleven.

| Criterion | Result | Evidence |
|---|---|---|
| 1. Revision `0011`, not null, default false, existing rows visible | Met | The migration and the model agree. `test_upgrade.py` upgrades a `0010` database holding a row and reads `hidden = 0`; `test_migrations.py` checks the column is not nullable. |
| 2. One spelling of the condition | Met | A search of the repositories, services and web code finds the comparison only in `visibility.py`. |
| 3. `VISIBLE` in every visible-only read; included queries unchanged | Met | Every entry of ADR-011's table was checked against the code, subqueries included. The included queries are not in the diff. The only other unfiltered reads are flag-table statements, which the plan leaves alone by a recorded decision. |
| 4. Equivalence test | Met | `test_hidden_equivalence.py` compares every read the criterion names, before and after a further import. It also asserts that hiding changed the dashboard, insights and CSV, and that the further import raised all three kinds of check. One filter is not exercised: issue 3. |
| 5. Hidden rows still included where they must be | Met | One unit test per item in `test_hidden_service.py`; saved import counts by AT-116. |
| 6. Hide button and form | Met | The route test checks the exact fields and the button in both the drawer and the page, and the safe `next`. The form has no `hx-*` attributes and sits outside the edit form, so typed values are not sent and no script is needed. |
| 7. Only `hidden` changes | Met | The unit test compares every column before and after, plus flags and learned rules. The service runs one update and nothing else. |
| 8. 404, 403 and login redirect | Met | `test_hide_routes.py` calls every listed address, including the group save and group undo. |
| 9. Pages with everything hidden | Met | The route test covers import-done, dashboard, list, insights, Settings and Review. |
| 10. Performance, tokens, 390 px | Met | The performance tests are in the passing run. The button uses token classes only. The browser test finds all four buttons on one row inside 390 px. |
| 11. Changelog and acceptance tests | Met | The entry is under Unreleased. AT-109 to AT-118 are enabled and pass. |

Other checks:

- **Acceptance tests:** the only edits are the ten deleted decorators and the `pytest` import they left unused. No assertion, input or expected text changed, and no earlier acceptance test file was touched.
- **Existing tests:** `test_upgrade.py` moved its row insert into a helper; its original test keeps its assertions.
- **Screen:** the task names no mockup. The built `transaction-edit` screen shows Delete and Hide on the left, Cancel and Save on the right, as planned. It was not compared with the older mockup, which has no Hide button.
- **CI and packs:** nothing under `.github/` changed, and no pack stage ran.

## Correctness Pass Findings

1. **Hide has no double-submit guard** (`_edit_form.html:81`). Confirmed by reading; not reproduced in a browser. The form posts natively and nothing in `app.js` disables the button, so a second POST finds no visible row and answers 404, as criterion 8 requires. The Delete question's form has the same gap. See issue 1.
2. **"Nothing unusual" can appear after hiding the flagged rows** (`imports/done.html:31`). Confirmed by reading: with no visible flagged row, `flags.total` is 0 and the page takes that branch. ADR-011 lists both queries as visible only, and a deleted row gives the same card, so it is a spec question. See issue 2.

## Issues

1. **Low, non-blocking. A double click on Hide can show a 404 page instead of returning to the list.** Doesn't block: a single press works, the transaction is correctly hidden, and no data is affected. Suggested: disable the button on submit, for the Delete question too.
2. **Low, non-blocking (spec question). An import's done page can say "Every payment in this import was recognised" when its flagged rows were hidden.** Doesn't block: it follows ADR-011, and only shows when an old import's done page is reopened. Resolved in the decision log. Suggested: wording that stays true, such as "There is nothing to review in this import."
3. **Low, non-blocking. No test would notice if the outer `VISIBLE` in `first_positions` were removed** (`db/repositories/flags.py:158`). It matters when a hidden row has the same merchant and date as the merchant's first visible payment, and a lower id: the "first payment" flag would then be missed. The seed's only hidden first payment is on a different date. Doesn't block: the filter is present and correct. Found by reading, not by removing it.

## Test Coverage Review

- **Every criterion** has a test that would fail without the change, except the changelog line, which needs none, and "no other module spells the condition", which was checked by searching.
- **Equivalence test:** Build reports that it failed when one subquery filter was removed. That was not repeated here, because QA does not change code. Issue 3 is the one gap found that could change a result.
- **Reads no flow can reach** (`uncategorised_ids`, `batch_purchases`) are tested directly.
- **Stand-ins (D-044):** no new test defines one for an internal interface; they use the shared `FakeClock`, `Site` and `Builders`.

## Follow-ups

Candidate follow-up task: **tidy up after Hide** (issues 1 to 3): guard the Hide and Delete forms against a double submit, reword the "Nothing unusual" card, and add a hidden same-day first payment to the equivalence seed. T041 adds more Hide forms, so the guard is best settled there.

Until T042 adds the hidden view, a hidden transaction can't be brought back in the app. The plan expects this within M6.
