# T029 notes

- Correctness pass: ran (medium). 7 findings (2 important, 5 nit). Passed all to QA. QA rejected #1, #5, #6; treated #2 and #3 as spec questions (decisions logged); #4 and #7 confirmed non-blocking. Verdict: Pass With Minor Issues.
- Not verified: the release workflow itself was never run (structure checked by tests only). Branch protection must let the bot push the bump commit (documented in RELEASING.md).

## Follow-ups
- Release hardening: resolve one SHA for both jobs, `uv sync --locked` before bump, job-level permissions, SHA-pin actions (if spec allows).
- RELEASING.md: say to move CHANGELOG `[Unreleased]` under the new version before release; rollback should cover reverting the bump commit, that a rerun bumps again, and repointing `latest`.
