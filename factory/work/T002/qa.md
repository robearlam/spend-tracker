# QA Review — T002: Login, sessions, lockout and the auth gate

Run: RUN-2026-12-20-T002-QA-2 (round 2, full re-review; replaces round 1)

## Verdict

Pass With Minor Issues

The round 1 blocking issue (lockout bypass under concurrent logins) is fixed in 1dd01df. Nothing else changed in `src/` or tests beyond `services/auth.py` and `tests/unit/test_auth_service.py`. `factory/validate all` reproduced: PASS (5/5), 440 passed, 73 skipped.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-001 logged-out `/dashboard` goes to `/login` | Met | Active in `tests/acceptance/test_f01_login.py`; gate is `require_login` plus `PUBLIC_PATHS`. |
| AT-010 correct login lands on `/dashboard` | Met | Active test passes. |
| AT-011 one message for both failures | Met | Same `InvalidCredentialsError`; dummy-hash verify for unknown user. |
| AT-012 five failures lock for 15 minutes | Met, including concurrency | `auth.login` now takes `_attempt_lock`, prunes, replays failures, and records the attempt before the argon2 verify. New unit test fires 12 parallel wrong logins and asserts exactly 5 checked, 7 locked, 5 rows stored. Sequential tests still pass. |
| Sessions: cookie flags, 30-day idle, 60 s refresh, hash only, logout | Met | Unchanged since round 1; tests pass. |
| Auth gate fails closed, HTMX `HX-Redirect` | Met | Unchanged. |
| Login form states, 400, username kept | Met | Unchanged. |
| Lockout survives restart | Met | Stored in `login_attempt`. |
| CSRF in session | Met | Unchanged. |
| Frame: Signed in as, Log out | Met | Unchanged. |
| Logs carry no identifiers | Met | Log lines unchanged. |
| Screen `login` at 1440 px | Met | Unchanged, `factory/screens/login.png`. |
| Screen `login` at 390 px | Not checked | As round 1 (Issue 4). |
| `factory/validate all` | Met | Reproduced, 5/5. |

Acceptance test files are not touched in the fix commit. No `.github/` changes. No test defines its own stand-in of an internal interface (the new test uses `SessionFactory`, the real engine and `FakeClock`).

## Correctness Pass Findings

1. Process-wide `threading.Lock` only holds in one process: **Spec question**, non-blocking. `cli.py` `serve` runs a single `uvicorn.run(create_app(...))` with no workers, and the app is a single-user self-hosted tool. The decision is recorded by Build and by me in the decision log. I did not re-read the ADRs and PRD for an explicit single-process statement. The conclusion rests on the CLI and the plan's single-user scope. Multi-process use would need a database-level guard (`BEGIN IMMEDIATE`).
2. Failure committed before the check and deleted only on success: **Confirmed, edge case**, non-blocking (Issue 2). A crash between the commit and the delete leaves a counted failure, which fails closed. A concurrent request can see an in-flight correct login as a fifth failure and be refused. That only happens with four earlier failures and two overlapping logins, and it is the same lock a wrong guess would trigger. It does not break AT-012 in normal use.
3. Docstring says locked path records nothing: **Confirmed**, nit (Issue 3). The locked path commits the prune only. No failure is recorded, so behaviour matches intent.
4. Success-path delete is committed only inside `sessions.start`: **Confirmed**, nit, non-blocking (Issue 2). An exception after the delete rolls it back and leaves the failure counted, which fails closed.
5. `Barrier(12)` has no timeout: **Confirmed**, nit (Issue 4). I did not run the test with the lock removed, which the rules don't allow. By construction, the barrier releases all 12 threads together, and argon2 takes tens of milliseconds, so without the lock all 12 would pass the check. The test is a credible regression guard.
6. No test of a successful login removing its row, or of a correct login concurrent with failures: **Confirmed**, nit (Issue 4). Success-path deletion is exercised indirectly by `test_a_success_does_not_clear_earlier_failures`.

Round 1 items 2 to 5 stay as recorded (spec questions or rejected).

## Issues

1. Resolved. Round 1 blocking lockout bypass is fixed and tested.
2. **Non-blocking, Low.** The attempt is committed as a failure before the password check and removed afterwards. A crash or later exception leaves a counted failure, and an in-flight correct login can be counted as a failure by a concurrent request. Both are fail-closed edge cases outside normal single-user use.
3. **Non-blocking, Low.** `login` docstring says locked refusals record nothing, but the prune is committed. Wording only.
4. **Non-blocking, Low.** Test gaps: `Barrier(12)` has no timeout, and no test covers a successful login removing its temporary row or a correct login concurrent with failures.
5. **Non-blocking, Low.** Session rows are never pruned unless presented again (round 1).
6. **Non-blocking, Low.** Login at 390 px not checked; no phone mockup (round 1).
7. **Non-blocking, Low.** Locked-out message shows no time remaining; spec-decided (round 1).

## Test Coverage Review

- Every criterion has a test that fails without the change, as in round 1.
- The new concurrency test covers the earlier gap (AT-012 under parallel attempts).
- Remaining gaps are listed in Issue 4 and Issue 6.

## Follow-ups

Candidate follow-up task: prune expired `user_session` rows, set a barrier timeout and add tests for success-path row removal and a correct login concurrent with failures, fix the `login` docstring, move the success delete into the same commit as session start, redirect stale `POST /login` made while logged in, and add a 390 px login render to the screens test. If multi-process deployment is ever supported, replace the process lock with a database-level guard.
