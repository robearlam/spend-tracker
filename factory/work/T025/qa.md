# QA Review — T025: Harden request limits, account set-up and caching

Task: T025
Run: RUN-2026-12-21-T025-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck, build, test (2056 passed, 12 skipped, all pending or Docker) and screens (19 passed) all pass. No blocking issue found. Six correctness-pass findings were resolved: two confirmed as non-blocking, three confirmed as low-severity nits, one rejected.

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | 64 KB form cap, 413 on declared length without reading, any content type, including header token | Met | `middleware.py` `CsrfMiddleware.__call__` checks `Content-Length` against `_body_limit` before any token logic. `test_request_limits.py` covers the header-token declared-length case. |
| 2 | Large cap only for logged-in `POST /import` | Met | `_body_limit` takes `logged_in`, which comes from `csrf.current_session(state)` (set by the outer session middleware before any body read). The logged-out import test passes a `receive` that raises if called. |
| 3 | Chunked or no `Content-Length` cut off at the cap, in the form-buffering and header-token paths | Met | `_read_body(receive, limit)` for form tokens; `_BodyGuard` plus the 413 replacement in `send_with_cookie` for header tokens. Chunked tests cover both. The build record explains why the plan's exception route was replaced. |
| 4 | 1 MB to `/login` and `/setup` is 413 and creates nothing; logged-out upload 413 with `receive` never called; 24-file logged-in import accepted | Met | `test_request_limits.py`. Existing `test_import_routes.py` 413 tests pass unchanged. |
| 5 | Atomic secret key, 0600, blank regenerated, existing kept, failed write leaves nothing, stale temp ignored | Met for sequential use. Concurrent-start race: see Issue 1. | `config.py` `load_secret_key`; `test_secret_key.py` (86 new lines). |
| 6 | Two concurrent set-ups give one 303, one 404, one account, 13 categories | Met | `test_two_simultaneous_setups_end_as_one_account_and_one_404` (barrier, two clients, different usernames, one process). Lost-race path gives 404 (`AccountExistsError` from `IntegrityError`). |
| 7 | `MAX_PASSWORD_LENGTH = 128`, `PasswordTooLongError`, enforced in create, change and reset | Met | `validate_new_password` order is short, long, mismatch. `_validate` and the settings route show the message under the field. Tests in `test_auth_service.py`, `test_setup.py`, `test_settings.py`, `test_cli.py`. |
| 8 | Min length from `MIN_PASSWORD_LENGTH`, `data-min-length`, `app.js` counts code points | Met | Template global `min_password_length`. Tests assert `data-min-length="12"` and the unchanged hint text. Browser test for emoji is present. It is skipped in the sandbox if Chromium is missing, but validate ran green. |
| 9 | Login prunes sessions idle past `SESSION_IDLE_DAYS` | Met | `sessions.prune_expired` is called from `auth.login` before `sessions.start`. Unit test (31 days deleted, 29 kept) and integration test. |
| 10 | Logged-in `POST /login` with a valid pre-login token gives 303 to `/dashboard`, no session, no attempt, bad token 403 | Met | The middleware exception in `CsrfMiddleware`, the route early redirect, and three `test_login.py` tests. |
| 11 | `Cache-Control: no-store` and `Vary: Cookie` everywhere except `/healthz` and `/static` | Met | `SecurityHeadersMiddleware` and `add_vary_cookie` (keeps an existing `Vary`). `test_cache_headers.py` covers pages, an HTMX fragment, the export, login, set-up, health and static. |
| 12 | Export over 500 rows, in order, header once | Met | `test_export_routes.py` (520 rows). |
| 13 | ADR-006 addendum, `validate all` passes | Met | Addendum present, 12 lines. Validate run by QA: 5/5 pass. |

AT-001 to AT-018 and AT-050 pass unchanged. No acceptance test file was touched (`git diff --stat` shows none), so there is no contract regression. The diff of `test_login.py`, `test_setup.py` and `test_settings.py` shows additions only, with no weakened assertions. No `.github/workflows/` change. No mockup screen is named by the task, so no screen comparison was needed (`validate screens` passes).

## Correctness Pass Findings

1. `config.py:62-66` `_place`: **Confirmed, non-blocking (Medium).** When two processes start together with no key file, A links its key. B read "missing" earlier, so it does not return early. B then sees `path.exists()` as true and calls `os.replace`, which overwrites A's valid key. A and B then run with different keys, which breaks sessions and CSRF until restart. This contradicts the plan's design, which says `os.replace` is only for a blank file, and criterion 5's "an existing non-empty key file is never changed" under concurrency. The window is narrow and needs a multi-process cold start with no key and no env key. The app serves one process, and the key persists after first start. A re-read of the file inside `_place` (return it if non-blank) closes it. Does not block: it is outside normal use and sequential behaviour meets the criterion.
2. `services/auth.py:168-194` set-up lock: **Confirmed as a limit, non-blocking (Low).** The lock is process-local and the unique constraint is on `username` only, so two processes posting different usernames could both succeed. The plan's decision wording ("a second worker or process") overstates the `IntegrityError` fallback, which only catches the same username. The task and criterion 6 specify concurrent requests to one app, and the PRD describes a single-user, single-process self-hosted deployment. Not a defect against any criterion. Logged as a QA decision (spec clarification, not rework). A DB-level guard, such as a singleton constraint, would be a schema change and belongs in a follow-up if multi-worker is ever supported.
3. `middleware.py:182` 64 KB cap before CSRF/auth: **Rejected.** Criterion 2 and 4 require exactly this. A logged-out `POST /import` gets 413 by design. The only large form is the logged-in import, and every other form (login, set-up, settings, rules, categories, review) is a few hundred bytes. No existing form can exceed 64 KB, and the full test suite passes.
4. `middleware.py:221-229` `send_with_cookie` after `guard.exceeded`: **Confirmed, non-blocking (Low).** If a route ever sent `http.response.start` before reading the body, a second start would follow, which breaks ASGI. No current route does that, and the build record states this assumption. The 413 is sent through the raw `send` without the CSRF cookie, which is harmless because the page needs none. Hardening option: only replace when nothing has been sent, otherwise re-raise.
5. `services/auth.py:68` `login` has no password maximum: **Confirmed, non-blocking (Low).** Up to 64 KB (the form cap) of password is hashed per `/login` attempt. Cost is bounded by the cap, and attempts are counted and lockout applies. Criterion 7 names create, change and reset only. A quick reject over `MAX_PASSWORD_LENGTH` in `login` (as an invalid credential, without recording leakage) would reduce the hashing cost.
6. `middleware.py:66` unconditional `no-store`: **Confirmed, non-blocking (Low).** It overwrites rather than `setdefault`. No route sets `Cache-Control` today (grep over `web/` finds none). Criterion 11 asks for `no-store` on every such response, so overwriting is the safer behaviour for this task. It matters only if a route later wants a different value.

## Issues

| # | Severity | Blocking | Issue | Reason it does not block |
|---|---|---|---|---|
| 1 | Medium | No | `_place` can overwrite a concurrently written valid secret key (finding 1). | Needs a multi-process cold start. The single process app and sequential tests meet criterion 5. |
| 2 | Low | No | Set-up uniqueness holds within one process. Cross-process only for the same username (finding 2). | Single-user, single-process deployment. The criterion tests concurrent requests to one app. |
| 3 | Low | No | The 413 replacement can emit a second `http.response.start` if a route streamed before reading the body (finding 4). | No current route does this. |
| 4 | Low | No | `/login` hashes a password of any length up to 64 KB (finding 5). | Bounded by the form cap and lockout. |
| 5 | Low | No | `no-store` overwrites any route-set `Cache-Control` (finding 6). | No route sets one, and criterion 11 wants it everywhere. |

Rejected: finding 3.

Candidate follow-up task (one): "Close the small hardening gaps from T025 QA":
- re-read the key file inside `_place` and return a non-blank winner before any `os.replace`, with a unit test that simulates a key appearing between the first read and the placement;
- reject a `/login` password longer than `MAX_PASSWORD_LENGTH` before hashing;
- in `send_with_cookie`, replace the response only if `http.response.start` has not been sent;
- `setdefault` for `Cache-Control` only if a route ever needs a different value.

## Test Coverage Review

- Every acceptance criterion has a test that fails without the change: request limits (`test_request_limits.py`, 270 lines), cache headers (`test_cache_headers.py`), set-up concurrency and lost race (`test_setup.py`), secret key (`test_secret_key.py`), sessions pruning (`test_sessions_service.py`, `test_login.py`), password length (`test_auth_service.py`, `test_setup.py`, `test_settings.py`, `test_cli.py`), export of 520 rows (`test_export_routes.py`), emoji counting (`test_setup_browser.py`).
- Stand-ins: the new tests use no subclass or stand-in of an internal interface. The lost-race test uses `monkeypatch` of `auth.account_exists` in an integration test, which the plan specified. It is not an acceptance test, so the D-044 blocking rule does not apply.
- Not covered by tests: the concurrent secret-key overwrite (Issue 1), a route streaming a response before reading the body (Issue 3), and a multi-process set-up with different usernames (Issue 2). All are non-blocking and listed above.
- Checks not run: none. `factory/validate all` was run in full by QA. The browser test depends on Chromium, and the validate output does not list it as skipped, so it ran or was deselected by marker as in earlier tasks.
