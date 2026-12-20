# T012 notes

- Planner had a restricted shell (couldn't list dirs); Build verified assumptions against code.
- Build 16819cf; I re-ran `factory/validate all`: 5/5 pass.
- Correctness pass: 3 findings. QA confirmed #1 (non-ASCII lowercase merchant + repeated rename-all; narrower than reported) and #3 (alias chain) as non-blocking; #2 (Edited badge stays) is a spec decision, non-blocking. Verdict: Pass With Minor Issues.
- QA could not check `.github/` diff or phone-width screens.

## Follow-ups
- Make merchant matching Unicode-safe and resolve alias chains (findings 1 and 3).
