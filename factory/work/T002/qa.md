# QA Review — T002: Login, sessions, lockout and the auth gate

Run: RUN-2026-12-20-T002-QA

## Verdict

Issues Found

One blocking issue: the lockout can be bypassed with parallel login attempts (Issue 1). Everything else passes. `factory/validate all` reproduced: PASS (5/5), 439 passed, 73 skipped.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-001 logged-out `/dashboard` goes to `/login` | Met | Active in `tests/acceptance/test_f01_login.py`; gate is `require_login` plus `PUBLIC_PATHS` in `web/dependencies.py`. |
| AT-010 correct login lands on `/dashboard` | Met | Active test passes; `web/routes/auth.py` gives 303 plus cookie. |
| AT-011 one message for both failures | Met | Same `InvalidCredentialsError`; unknown user verifies against a dummy hash. |
| AT-012 five failures lock for 15 minutes | Met in sequential use | `domain/lockout.py` replay; locked attempts not recorded. Not met under concurrency (Issue 1). |
| Sessions: cookie flags, 30-day idle, 60 s refresh, hash only, logout deletes | Met | `services/sessions.py`, `session_middleware.py`; unit and integration tests. |
| Auth gate fails closed, HTMX gets `HX-Redirect` | Met | App-wide dependency; gate walk test. |
| Login form states, 400 on failure, username kept | Met | `routes/auth.py`, `auth/login.html`. |
| Lockout survives restart | Met | Stored in `login_attempt`; restart test. |
| CSRF: logged-in requests accept only the session token | Met | `middleware.py` diff; pre-login double-submit unchanged. |
| Frame: Signed in as, Log out in sidebar, md icon and drawer | Met | Build record; control-style deviation is decided and matches the mockup. |
| Logs carry no identifiers | Met | `Failed login attempt`, `Login refused while locked`; caplog test. |
| Screen `login` matches mockup at 1440 px | Met | `factory/screens/login.png` vs `factory/design/screens/login.png`: same layout, alert, fields, button. |
| Screen `login` at 390 px | Not checked | Screens harness renders login at 1440 only; Build did not check; I could not render it. No phone mockup exists. Issue 4. |
| `factory/validate all` | Met | Reproduced, PASS 5/5. |

Acceptance test diff: only the four `skip` decorators were deleted; no assertions changed. `factory/backlog/acceptance.toml` enables exactly AT-001, AT-010, AT-011, AT-012. No `.github/` changes. No test defines its own stand-in of an internal interface.

Plan deviations (lockout replay, Log out control style) are recorded in `factory/decisions.md` and accepted. The replay is correct: 30-minute retention never drops a failure that affects a live lock.

## Correctness Pass Findings

1. Lockout bypass with parallel attempts: **Confirmed**, blocking (Issue 1). `auth.login` reads failures, checks `is_locked`, runs argon2 verify, and only then commits the `LoginAttempt` (`services/auth.py` lines 61 to 77). Sync routes run in a threadpool, so concurrent requests all read the same count. No test covers it.
2. Stale pre-login form gets 403 inside a session: **Spec question**, non-blocking. The plan says logged-in requests accept only the session token. Recorded in the decision log.
3. Session rows only deleted when presented again: **Confirmed**, Low, non-blocking (Issue 3).
4. Locked-out login returns 400 with a fixed "15 minutes" message: **Spec question**, non-blocking. Plan and AT-012 fix status and wording. Recorded in the decision log.
5. Lock replayed from retained failures; success does not clear them: **Rejected**. The plan says a success does not clear failures; 30-minute retention is safe for a 15-minute window plus 15-minute lock.

## Issues

1. **Blocking, Medium (security).** Lockout bypass with concurrent logins. `src/spend_tracker/services/auth.py` `login()` records the failure only after the argon2 verify, so check and record are not atomic. Parallel requests all pass the check before any failure is committed, so the 5-attempt limit (AT-012, plan criterion 4) does not hold against concurrent guessing. Fix: record the failure before the verify and void it on success, or serialise check plus record (`BEGIN IMMEDIATE` or a process-wide lock). Add a test running concurrent wrong logins and asserting at most 5 are checked.
2. **Non-blocking, Low.** Stale pre-login form inside a session gets 403. Spec-decided.
3. **Non-blocking, Low.** Session rows are never pruned unless presented again. One row per login in a single-user app; no criterion broken.
4. **Non-blocking, Low.** Login at 390 px not checked by Build or QA; shares the `auth.html` card layout with the reviewed setup page; no phone mockup.
5. **Non-blocking, Low.** Locked-out message does not show time remaining (spec-decided).

## Test Coverage Review

- Each criterion has a test that fails without the change: the four acceptance tests, `test_sessions_service.py`, `test_lockout.py`, `test_auth_service.py`, `test_auth_gate.py`, `test_login.py` (cookie flags, CSRF, restart, logs, states), the migration comparison and browser frame tests.
- Gap: no test of concurrent login attempts (Issue 1).
- Gap: no test of the phone-width login page.
- Existing tests that assumed an open dashboard were updated to log in; pre-login CSRF assertions were left as they were.

## Follow-ups

Candidate follow-up task: prune expired `user_session` rows at login or startup, redirect a stale `POST /login` made while logged in, and add a 390 px login render to the screens test.
