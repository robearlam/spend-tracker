# T007 notes

- Correctness pass: /code-review medium found 6 items (1 "important", 5 nits). Passed to QA as carry-forwards. QA rejected 1 (credits sum: only purchase/refund/repayment types exist), confirmed the rest as non-blocking. The "important" one (a correction that re-reads to zero rows leaves the file unreadable, with no undo) is a dead end the plan's Risks section explicitly accepted; the user can cancel.
- Not verified by eye: phone-width import-preview screenshot; totals warning has no screenshot (covered by integration tests).

## Follow-ups
- Template whitespace in `_file_section.html` (`id="file-N"data-testid`, `{% set has_lines =`).
- Keep the previous reading, or offer undo, when a correction re-reads to no rows.
- Server-side check that a correction applies (two_dates_seen / balance_column_found).
- Make the layout upsert race-safe (ON CONFLICT) and allow clearing a stored layout.
