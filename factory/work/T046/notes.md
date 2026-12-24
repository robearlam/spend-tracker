# T046 notes

- Correctness pass: 8 findings. QA confirmed 1-7 (all non-blocking) and rejected 8 (unused
  `PENDING_CATEGORY`: only skip decorators may be removed from acceptance tests).
- QA: Pass With Minor Issues; `factory/validate all` 5/5. Docker and installer tests were skipped, not run.
- Binds T047: the last `to` in the address is the category when `bulk=moved`, any earlier one is the
  custom-range end. T047 can reuse `_resolve` in `services/bulk.py`. If it adds Delete to the bar
  and the category select is made `required`, Delete needs `formnovalidate`.
- Not observed in a browser or screen reader (read from code only): findings 2, 4 and 5.

## Follow-ups

- Bulk bar polish (T047 could take it): Apply with no category silently drops all ticks; the bar
  appearing shifts rows under the pointer and is not sticky; the message repeats on reload; focus is
  lost after "Select all N matching"; message and count are not announced; no thousands separator in
  the message; two lost spaces (`transactions/index.html` `colspan`, a comment in `app.js`).
