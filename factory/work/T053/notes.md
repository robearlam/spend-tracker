# T053 notes

- Correctness pass: 4 findings, none blocking. QA confirmed all four: 1 (`New` on refund-only
  merchants) and 2 (stale `open=N` rank) are spec questions under ADR-014 and are logged in
  decisions; 3 (no anchor without JavaScript) and 4 (focus lost after paging) are Low.
- QA verdict: Pass With Minor Issues. `factory/validate all` rerun by QA: passed.
- Not verified: dark mode by eye (no screenshot); finding 4 was read from code, not run;
  Docker and installer tests were skipped.

## Follow-ups

- Reporting merchant list polish: anchor the no-JavaScript merchant links, keep keyboard focus
  after paging in the panel, and lay the doughnut out beside its table at 1024 to 1279 px when
  Breakdown has the full width.
- Milestone review: decide whether `New` should be narrowed (needs an ADR-014 change).
