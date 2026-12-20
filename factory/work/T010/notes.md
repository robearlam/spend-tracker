# T010 notes

- Plan written; Build committed af22e5b, `factory/validate all` passed (1062 passed, 42 skipped).
- Build left `factory/decisions.md` modified but uncommitted (it is append-only via `factory-state decision add`).
- Correctness pass (/code-review medium): 6 findings (1 important, 5 nits), all passed to QA as carry-forwards. QA decision: 1 and 2 are spec questions (plan-chosen, decisions logged); 3, 4, 5 confirmed Low/non-blocking; 6 rejected (matches phone mockup). Verdict Pass With Minor Issues.

## Follow-ups
- "Dashboard polish": share-of-positive-spend denominator so table matches doughnut (finding 1); hide 0.0% change chip; use PHONE_LIST_SHOWN in templates; add Vary/no-store on /dashboard. Fits T011 or T012.
