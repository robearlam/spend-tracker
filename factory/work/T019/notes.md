# T019 orchestrator notes

- Plan and Build passed first time. Build commit 60f653e; validate all green per build record.
- Correctness pass (code-review medium) ran: 6 findings (2 marked important, 4 nits). All passed to QA as carry-forwards; QA decides each.
  1. review.py:230 candidate's own gap from last earlier charge not checked (one-off after long gap flagged).
  2. recurring.py:54 baseline is the latest charge only; odd charge in the run skews baseline.
  3. review.py:156 flag_batch docstring omits price-change check (nit).
  4. recurring.py:30 group_by_month unused in src (nit).
  5. recurring.py:25 displayed rounded percent can read 10% while flagged (nit).
  6. flags.py:147 history query unbounded (nit).
- QA: Pass With Minor Issues, no blocking. Findings 1, 2, 5 = spec questions (non-blocking); 3, 6 confirmed nits; 4 rejected (T022 reuse).

## Follow-ups
- Add cadence check for the new charge itself, an agreement check across the last three amounts, and fix the flag_batch docstring. Needs a PRD call on "roughly monthly".
