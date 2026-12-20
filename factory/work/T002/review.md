# QA Review — T002: Login, sessions, lockout and the auth gate

Run: RUN-2026-12-20-T002-QA

## Verdict

Issues Found

One blocking issue: the lockout can be bypassed with parallel login attempts (Issue 1). Everything else passes. `factory/validate all` reproduced: PASS (5/5), 439 passed, 73 skipped.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-001 logged-out `/dashboard` goes to `/login` | Met | Active in `tests/acceptance/test_f01_login.py`; the gate is `require_login` plus `PUBLIC_PATHS` in `web/dependencies.py`. |
| AT-010 correct login lands on `/dashboard` | Met | Active test passes; `web/routes/auth.py` gives 303 plus cookie. |
| AT-011 one message for both failures | Met | Same `InvalidCredentialsError`; an unknown user verifies against a dummy hash. |
| AT-012 five failures lock for 15 minutes | Met in sequential use | `domain/lockout.py` replay; locked attempts are not recorded. Not met under concurrency (Issue 1). |
| Sessions: cookie flags, 30-day idle, 60 s refresh, hash only, logout deletes | Met | `services/sessions.py`, `session_middleware.py`; unit and integration tests. |
| Auth gate fails closed, HTMX gets `HX-Redirect` | Met | App-wide dependency; gate walk test. |
| Login form states, 400 on failure, username kept | Met | `routes/auth.py`, `auth/login.html`. |
| Lockout survives restart | Met | Stored in `login_attempt`; restart test. |
| CSRF: logged-in requests accept only the session token | Met | `middleware.py` diff; pre-login double-submit unchanged. |
| Frame: Signed in as, Log out in sidebar, md icon and drawer | Met | Build record; deviation on control style is decided and matches the mockup. |
| Logs carry no identifiers | Met | `Failed login attempt` and `Login refused while locked`; caplog test. |
| Screen `login` matches mockup at 1440 px | Met | `factory/screens/login.png` compared with `factory/design/screens/login.png`: same layout, alert, field sizes and button. |
| Screen `login` at 390 px in all three states | Not checked | The screens harness renders login at 1440 only, Build never checked 390, and I could not render it. Non-blocking (no phone mockup exists); recorded as Issue 4. |
| `factory/validate all` | Met | Reproduced, PASS 5/5. |

Acceptance tests diff: only the four `skip` decorators were deleted; no assertions changed. `factory/backlog/acceptance.toml` enables exactly AT-001, AT-010, AT-011 and AT-012. No `.github/` changes. No test defines its own stand-in of an internal interface.

Plan deviations: the lockout replay and the Log out control style are both recorded in `factory/decisions.md`. The replay is correct: retention of 30 minutes (window plus lockout) can never drop a failure that affects a live lock.

## Correctness Pass Findings

1. Lockout bypass with parallel attempts: **Confirmed**, blocking (Issue 1). `auth.login` reads the failures, checks `is_locked`, runs the slow argon2 verify, and only then adds and commits the `LoginAttempt` (`services/auth.py` lines 61 to 77). Sync routes run in a threadpool, so N concurrent requests all read the same failure count and each gets a guess. The bound is the threadpool size per burst, not 5. No test covers it.
2. Stale pre-login form gets 403 inside a session: **Spec question**, non-blocking. The plan's decision states that logged-in requests accept only the session token. Resolution recorded in the decision log.
3. Expired or abandoned session rows are only deleted when presented again: **Confirmed**, Low, non-blocking (Issue 3). One row per login in a single-user app grows slowly.
4. A locked-out login returns 400 and the fixed text "Try again in 15 minutes.": **Spec question**, non-blocking. The plan and AT-012 fix the 400 status and the exact text. Resolution recorded in the decision log.
5. Lock state is replayed from retained failures, and a success does not clear failures: **Rejected**. The plan explicitly says a success does not clear failures. The 30-minute retention is safe because the window is 15 minutes and a lock lasts 15 minutes.

## Issues

1. **Blocking, Medium (security).** Lockout bypass with concurrent logins. `src/spend_tracker/services/auth.py` `login()`: the failure is recorded only after the argon2 verify, so the check and the record are not atomic. Parallel requests all pass the check before any failure is committed, so the 5-attempt limit (AT-012, plan criterion 4) does not hold against concurrent guessing. Fix: record the failure before the slow verify and delete or void it on success, or serialise the check and record (for example `BEGIN IMMEDIATE`, or a process-wide lock around check plus record). Add a test that runs concurrent wrong logins and asserts at most 5 are checked.
2. **Non-blocking, Low.** Stale pre-login form inside a session gets 403 (correctness finding 2). Spec-decided; a later task can add a friendlier redirect for `POST /login` when logged in.
3. **Non-blocking, Low.** Session rows are never pruned unless presented again. One row per login, so no practical impact. Does not break a criterion.
4. **Non-blocking, Low.** The login screen at 390 px was not checked by Build or by me, and the screens test renders only 1440. The shared `auth.html` card layout is used by the already reviewed setup page, so the risk is low. No phone mockup exists.
5. **Non-blocking, Low.** The locked-out message does not show the time remaining (spec-decided, finding 4).

## Test Coverage Review

- Each acceptance criterion has a test that fails without the change: the four acceptance tests, `test_sessions_service.py` (59 s, 61 s, 30 days boundaries, hash-only storage, `end`, `end_all`), `test_lockout.py`, `test_auth_service.py` (lockout table), `test_auth_gate.py` (route walk, HTMX), `test_login.py` (cookie flags, CSRF, restart, logs, states), the migration comparison, and browser frame tests.
- Gap: nothing tests concurrent login attempts. That is why Issue 1 went unnoticed.
- Gap: no test of the phone-width login page.
- Existing tests that assumed an open dashboard were updated to log in; assertions about pre-login CSRF were left as they were.

## Follow-ups

Candidate follow-up task (non-blocking items): prune expired `user_session` rows at login or startup, redirect a stale `POST /login` made while logged in, and add a 390 px render of the login screen to the screens test.
