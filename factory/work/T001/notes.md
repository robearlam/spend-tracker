# T001 notes

- Plan: written, advanced. Build: commit d0e4e8d, validate all passed 5/5 (verified commit exists, tree clean apart from factory files).
- Correctness pass (/code-review medium): 7 findings (3 important, 4 nit). Passed all to QA. QA confirmed 1, 3, 4, 6 (non-blocking), partly confirmed 2 (no second account possible; loser gets a 500), rejected 5 (planned, /login arrives in T002), treated 7 as authorised by plan decision 3. No blocking issues. Verdict: Pass With Minor Issues.
- QA wrote its review to factory/work/T001/qa.md (the correct artifact path).

## Follow-ups
- Harden setup and secret key handling: atomic secret key write plus empty-key check; handle IntegrityError on concurrent /setup (404 not 500); body size cap in CsrfMiddleware; MAX_PASSWORD_LENGTH in thresholds.py; pass min password length to the JS from the template and count code points. Pair with T005, which revisits body buffering.
