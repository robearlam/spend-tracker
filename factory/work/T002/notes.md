# T002 orchestrator notes

- Plan -> Build -> QA round 1. Build commit 09619e2; validate all passed (439 passed, 73 skipped).
- Correctness pass (/code-review medium): 5 findings. QA confirmed #1 (blocking), #3 (low); treated #2 and #4 as spec-decided (non-blocking); rejected #5.
- QA artifact is factory/work/T002/qa.md. A stray duplicate factory/work/T002/review.md may exist and can be ignored.
- Sent back to Build once: concurrent-login lockout bypass (services/auth.py login()).
- Unverified: login page at 390px (no phone mockup, screens harness renders 1440 only).

## Follow-ups
- Prune expired user_session rows at login or startup.
- Redirect a stale POST /login made while logged in, instead of a 403.
- Add a 390px login render to the screens test.
- Locked-out message shows fixed "15 minutes" regardless of time remaining (spec-decided; revisit if PRD changes).
