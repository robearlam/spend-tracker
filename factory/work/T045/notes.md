# T045 notes

- Correctness pass: 2 findings. QA confirmed the year-9999 overflow (Medium, non-blocking: needs a
  statement printed or misread as 9999, the edit form refuses it, deleting the import recovers, and
  December 9999 already failed before this task). The silently ignored `To = 9999-12-31` is the
  plan's design; logged as non-blocking. Detail in `qa.md`.
- Not verified: QA did not view dark mode, the week view or the custom range view (Build reports
  checking the range error in dark and the week view in light). Docker installer tests were skipped.

## Follow-ups

- A visible transaction dated in year 9999 makes `/transactions` (default and `?month=all`) answer
  500 (`domain/periods.py`, `_choices`; week and year ends overflow). Cap period ends at
  `dt.date.max` or bound dates at import, with tests.
