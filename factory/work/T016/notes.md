# T016 notes

- Plan: planner could not log 8 of its 10 decisions (permission denied); I logged them in 4 grouped entries via `factory-state decision add`.
- Build: commit f980080; I re-ran `factory/validate all`, 5/5 pass.
- Correctness pass: 4 findings, all nits. QA rejected 3 as defects (second-session nav count, `_whole`, unknown flag code) and treated the `text-white` / `text-[10px]` badge as a spec question, recorded in the decision log. QA verdict: Pass With Minor Issues.
- QA wrote the review to both `qa.md` and `review.md`; the hook checks `qa.md`.

## Follow-ups
- Unknown flag code in `services/review.py` would 500 /review; make it skip or fall back to generic text.
- Badge uses raw `text-white` and `text-[10px]`; consider a token.
- T017: clear `scope["state"]["review_count"]` when a route changes flags and renders in the same request. A transaction later edited to a repayment keeps its flag.
