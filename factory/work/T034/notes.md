# T034 notes

- Plan, Build (112f40c, validate all 5/5) and QA (Pass With Minor Issues) done in one pass.
- Correctness pass: 4 findings. QA confirmed 3 as non-blocking, rejected 1 (Undo `suggest=1`: report is always an InsightsReport).
- Unverified: the Enter-sends-one-POST browser test can't be shown to fail on base. Firefox and Safari untried.

## Follow-ups
- Budget cell `hx-sync="this:drop"`: a second change made while a save is in flight is dropped. Consider a smarter dedupe of the paired change+submit.
- `hx-preserve` on the suggest form keeps a stale error state across dismiss/undo swaps.
- `auth.login` docstring omits `PasswordTooLongError`.
- Bulk-save uses a -1 id workaround for bad ids. Add a validate call in the service.
