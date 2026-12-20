# T006 notes

- Plan, Build (100f3cf) and QA done. QA verdict: Pass With Minor Issues, no blocking issues.
- Correctness pass (/code-review medium): 4 findings, all nits. QA confirmed 1-3 as non-blocking and rejected 4 as a defect (matches plan and design standard).
- QA wrote `qa.md` and a duplicate `review.md`. I told it to use `review.md` and it also made `qa.md`. I couldn't check that the Stop hook accepted `qa.md`, but `advance` succeeded.
- Build left `factory/decisions.md` and `factory/work/T006/` uncommitted. I left them for the factory's ship step.

## Follow-ups
- Clamp `shift_month` and `month_bounds` to years 1 to 9999 (overflow at 9999-12).
- Fold non-ASCII case in transaction search (SQLite lower/LIKE is ASCII-only).
- Delete the unused `PENDING_PASSWORDS` constant in `tests/acceptance/test_f01_login.py`.
- Spec question: should month arrows skip months with no data?
