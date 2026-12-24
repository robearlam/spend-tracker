# T047 notes

- Correctness pass: 4 findings. QA confirmed all four by reading the code (not by running it); none blocking.
  Two are spec questions (period fallback after emptying the newest or oldest period; "select all
  matching" checks only the count), two are Low (double click on single-row delete; thousands separator).
- QA verdict: Pass With Minor Issues. `factory/validate all` passed 5/5; Docker and installer tests skipped.
- Not checked visually: the bulk Delete button, the delete question, the table at 768-1023 px.

## Follow-ups

- "Delete polish": the cleanups grouped in `qa.md`.
