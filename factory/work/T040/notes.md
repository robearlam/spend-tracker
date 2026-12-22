# T040 notes

## Stages
- Plan, Build (f6008fd) and QA done. QA: Pass With Minor Issues, no blocking issues.
- Correctness pass: 2 findings, both confirmed by QA as Low and non-blocking.

## Carry-forwards
- T041 adds more Hide forms: settle the double-submit guard there (Hide and the Delete question).
- Until T042 adds Show hidden, a hidden transaction can't be brought back in the app. Don't
  cut a release between T040 and T042.

## Housekeeping
- `review.md` in this folder is an identical copy of `qa.md`: the QA dispatch named the wrong
  path. `qa.md` is the artifact; `review.md` can be deleted.

## Follow-ups
- Tidy up after Hide: guard the Hide and Delete forms against a double submit (a second POST
  answers 404); reword the import-done "Nothing unusual" card for imports whose flagged rows are
  hidden; add a hidden same-day, lower-id first payment to the equivalence seed so the outer
  `VISIBLE` in `first_positions` is exercised.
