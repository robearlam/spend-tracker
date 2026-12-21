# T026 — Statement reader and column-correction edge cases
Epic: E8
Milestone: M2
Depends on: T007, T008
Size: M
Priority: 220
Acceptance tests: None

## Summary

The reader stops mis-reading two known edge cases, and a column correction can no longer leave the user with an empty preview or a lost layout. This clears the follow-ups from T004, T007 and T008.

## Scope

In scope:
- **Reader (T004 follow-up):** cap the trailing whole-number run for zero-decimal currencies (a store code after a JPY amount is not part of the amount); restrict the totals fallback to a single label and its first amount (so a stray number in a footer is not taken as the statement total, which T007's warning consumes); run `extract_tables` only when no text header was found. Add tests for the two defects with synthetic statements built in `tests/support/statements.py`.
- **Corrections (T007 follow-ups):** when a correction re-reads a file to no rows, keep the previous reading and say so (or offer Undo), never an empty preview; check server-side that a correction applies (a `swap_date` only when two date columns were seen, a `no_balance` only when a balance column was found), otherwise refuse with a message; make the layout upsert race-safe (`ON CONFLICT`) and let the user clear a stored layout from the preview; fix the template whitespace in `_file_section.html` (`id="file-N"data-testid`, `{% set has_lines =`).
- **Screens (T008 follow-up):** the design dataset for `import-preview.png` includes a duplicates scenario so the screens test shows the duplicates block and pills.

Out of scope: the PRD rulings (see Notes); support for any new statement layout; the "identical purchase, both kept" note.

## Acceptance Criteria

- [ ] Unit tests: a JPY line with a store code after the amount reads only the amount; a footer with two numbers does not become the totals; a PDF with a text header never calls `extract_tables`.
- [ ] Integration tests: an empty re-read keeps the old rows; an inapplicable correction is refused; two concurrent corrections for one layout leave one row; clearing a layout removes it.
- [ ] `factory/validate screens` shows the duplicates block on `import-preview`.
- [ ] M1 acceptance tests AT-020 to AT-031 still pass; none is edited.
- [ ] `factory/validate all` passes.

## Notes

- Two PRD questions from T008's QA are not decided here: whether a transaction's type is part of the duplicate key (a refund against a purchase of the same amount), and what overlap inside one upload means. They are listed in the M1 retrospective for the human. Do not change duplicate behaviour in this task.
