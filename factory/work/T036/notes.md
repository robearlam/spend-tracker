# T036 notes

- Build commit `1e52287`; `factory/validate all` passed 5/5, rerun by QA (2354 passed, 3 Docker tests skipped, 19 screens).
- Correctness pass: 2 findings. QA confirmed both behaviours from the code and judged both non-blocking (see `factory/decisions.md`):
  1. Mark reviewed with no category keeps the flags, so import-done stops counting still-uncategorised rows. Required by ADR-009 and the task criteria.
  2. Undo returns to page 1 of Review, matching the single-card Undo as the task scope asks.
- Not verified visually: no screenshot shows a toast.

## Follow-ups

- Review Undo polish: keep the current page on Undo, and decide whether import-done should count still-uncategorised kept rows.
