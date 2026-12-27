# QA Review — T049: Share the timeframe resolver and picker

Task: T049
Run: RUN-2026-12-28-T049-QA
Date: 2026-12-28
Reviewed: abb0752ccd7081b52e346747fd38c6ede776e564..HEAD (99c3f2c)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun here and passed 5/5 (test: 2865 passed, 45 skipped; screens: 19 passed). The skips are pending increment 6 acceptance tests plus tests that need an opt-in, such as the Docker and installer ones; no T049 criterion depends on them.

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | `services/timeframes.py` defines `TimeframeView` and `resolve_timeframe`; `services/transactions.py` imports both, with no second copy | Met | A diff with moved-line detection shows the class, `_choices` and the resolver body as moved lines; only the `def` line is new (the public name). A search finds one definition of each |
| 2 | Same class through `transactions`, mypy strict passes, `list_transactions` unchanged | Met | Explicit re-export; identity test; typecheck passes. In `list_transactions` only the called name changed. `test_transactions_service.py` passes unedited |
| 3 | The macro holds the picker, arrows, range form and error; action and hidden fields are arguments; nothing names Transactions | Met | `macros/timeframe_picker.html` read in full; `test_the_range_form_takes_its_action_and_hidden_fields_from_the_caller` renders it with `/elsewhere` |
| 4 | The page calls the macro with `/transactions`; ids, texts, addresses, attributes, classes and hidden fields unchanged | Met | Ignoring indentation, the only markup lines that differ are those using `href`, `action` and `hidden`. The hidden pairs keep their order and their old conditions: `q` and `type` when not empty, `category` when not None. Picker, arrow, range form and reversed range route tests pass unedited. See issue 1 |
| 5 | Existing tests pass unedited, including AT-140 to AT-148 | Met | The diff adds two test files and edits none. `test_f06_timeframes.py` and `test_f08_row_delete.py` have no skip decorator, and the full suite passed |
| 6 | The Transactions screens match the mockups as before | Met | See Screens |

**Screens.** `factory/screens/transactions.png` and `transactions-phone.png` were read beside their mockups. The frame, header, month control, filters, table and phone cards follow the mockups. The differences are the timeframe picker, "Show hidden", row selection and row delete (added by earlier increments), the missing phone "To review" chip, and seeded data. None comes from a line this task changed. No screenshot from before the change exists, so "as before" rests on the markup comparison, not on an image comparison. The screenshots show the month view only; the week, year, all time and custom range views were checked from the markup and tests, not visually.

**Design and contract.** The code follows the plan, ADR-014 and the ADR-013 amendment. The import contracts pass. No `.github/`, dependency, schema, route or acceptance test change. The new tests define no stand-in of an internal interface; `_href` is the macro's URL argument.

## Correctness Pass Findings

The pass reported no findings, so there is nothing to resolve. It did not run tests or lint; both were run here.

## Issues

Non-blocking:

1. **Low — No test covers the category in the Transactions range form.** `web/templates/transactions/index.html:34`. `test_the_range_form_is_prefilled_and_carries_the_filters` uses only `q` and `type`, and the new macro test uses made-up names. Dropping the `category` pair from the call would lose the category filter when a range is submitted, and no test found here would fail. Does not block: the code is correct by reading, and the gap predates this task.

## Test Coverage Review

- Criteria 1 and 2: the new unit test covers a week address (kind, parameters, arrows, all five choices, range values) and the class identity. The existing service tests cover the other timeframes and the fallbacks through `list_transactions`.
- Criterion 3: the new rendering test fails if the action or hidden fields are fixed in the macro, or if empty pairs are written. It keeps a value of 0, which guards the not-None rule.
- Criterion 4: existing route and browser tests cover links, the current choice, arrows, labels, prefill, `q` and `type`, and the reversed range. Two gaps: the category pair (issue 1), and the `range-error` id with its `aria-describedby`, which are moved lines checked by reading only.
- Criterion 5: the full suite. Criterion 6: the screens run and the comparison above.

## Follow-ups

One small candidate, which can join T050 because Reporting's range form must also carry the category: add a category to the Transactions range form test.
