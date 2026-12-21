# T021 notes

- Plan stage: orchestrator dispatched the planner with `model: opus` instead of the `next.model` (`sonnet`). This was an error and it was not redone. The plan was accepted as written.
- Build: commit 5119923. I re-ran `factory/validate all` myself and it passed 5/5. Build excluded `Other` from creep, which is logged as a decision.
- Correctness pass (medium): 4 findings. QA confirmed 3 as non-blocking and rejected 1. The confirmed ones are the possible double-count of small purchases inside a creeping category, the "12-month" wording, and the "at most" comment on SMALL_PURCHASE_MAX_MINOR. The rejected one is risers not skipping `Other`. QA verdict: Pass With Minor Issues.
- Follow-ups: tidy the three confirmed findings together with T022's ranking work.
- Plan carry-forwards for Build: plan.md covers all of them (text filter formats numbers as money, so counts and percentages go in as plain text and braces must be escaped; correct the RISER_* comments in thresholds.py; risers skip merchants with creep or small-purchase recommendations).
