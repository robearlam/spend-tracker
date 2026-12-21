# Task Plan — T025: Harden request limits, account set-up and caching

Task: T025
Run: RUN-2026-12-21-T025-PLAN
Date: 2026-12-21

## Goal

Small and unauthenticated form requests can no longer make the server buffer a statement-sized body. Only an authenticated `POST /import` may be that large. Two simultaneous first-run set-ups end as one account and one 404, never a 500, and the secret key file is written safely. Expired login sessions are cleaned up, a stale login form posted while logged in is harmless, and every page or export that can show transactions is marked not cacheable.

## Acceptance Criteria

No AT-… acceptance test is turned on by this task (task file: "Acceptance tests: None"). AT-001 to AT-018 and AT-050 must keep passing; no acceptance assertion is edited.

Body limits
1. `MAX_FORM_BODY_BYTES = 64 * 1024` is added to `domain/thresholds.py`. Any POST/PUT/PATCH/DELETE whose `Content-Length` is over its cap gets 413 (the "Too large" page) without reading the body. This holds for every content type, including a form body that carries the CSRF token in the `X-CSRF-Token` header.
2. The cap for a request is `MAX_UPLOAD_BODY_BYTES` only when it is `POST /import` AND the request has a valid logged-in session (known before any body is read). All other requests, including a logged-out `POST /import`, get `MAX_FORM_BODY_BYTES`.
3. A body with no or a wrong `Content-Length` (chunked) is cut off with 413 as soon as the bytes read pass the cap. This applies while the middleware buffers the form to find the token, and while the route reads a body whose token was in the header.
4. A 1 MB body to `/login` and to `/setup` is refused 413 and creates nothing. A statement-sized upload from a logged-out client is refused 413 with the ASGI `receive` never called. The largest allowed authenticated import (24 files at the file cap, within `MAX_UPLOAD_BODY_BYTES`) is still accepted. The existing 413 tests still pass.

Set-up robustness
5. `load_secret_key` writes the key atomically (temp file in the data dir, mode 0600, then link or rename). An existing non-empty key file is never changed. An empty or whitespace-only key file is regenerated. A failed write leaves neither a key file nor a temp file. A stale temp file from a crash is ignored.
6. Two concurrent first `POST /setup` requests with valid forms give exactly one 303 and one 404, one account row and 13 categories.
7. `MAX_PASSWORD_LENGTH = 128` is added to `domain/thresholds.py`, with a new `PasswordTooLongError` whose message is `Password must be at most 128 characters`. Create account, Settings change-password and `reset-password` all refuse a longer password through `validate_new_password`, and show it under the field.
8. The create-account and Settings templates take the minimum length from `MIN_PASSWORD_LENGTH` (hint "At least 12 characters", Settings sentence, and a `data-min-length` attribute on the password input). `app.js` reads that attribute instead of its own constant and counts code points (`[...value].length`), so a password of 12 emoji counts as 12 and 6 emoji as 6. Settings has no literal 12 left.

Sessions
9. Logging in deletes every `user_session` row idle for longer than `SESSION_IDLE_DAYS`. A live session is kept.
10. `POST /login` made while already logged in, with a valid pre-login form token, answers 303 to `/dashboard`. It creates no session, records no login attempt and does not check the password. A bad token is still 403.

Caching
11. Every response except `/healthz` and `/static/...` carries `Cache-Control: no-store` and `Vary: Cookie` (an existing `Vary` value is kept and `Cookie` added). This covers authenticated pages, HTMX fragments, redirects, `/settings/export.csv`, and the login and set-up pages (which embed a CSRF token). `/healthz` and static files carry neither.

Tests and docs
12. An HTTP-level export test imports more than `EXPORT_CHUNK_ROWS` (500) transactions and checks the CSV has every row once, in order, with the header once.
13. ADR-006 gets a dated addendum with the chosen caps. `factory/validate all` passes.

## Design

HTTP behaviour (no new routes, no new UI, no schema change).

- 413 uses the existing `TOO_LARGE_PAGE`. Its wording says "That upload is too big. Go back and choose fewer or smaller files." That wording is kept, and the existing tests assert it.
- Header table, set in `SecurityHeadersMiddleware` after `call_next`:

| Path | `Cache-Control` | `Vary` |
|---|---|---|
| `/healthz`, `/static`, `/static/...` | not set | not set |
| everything else | `no-store` | `Cookie` (appended to any existing value) |

- Constants (`domain/thresholds.py`, each with a comment): `MAX_FORM_BODY_BYTES = 64 * 1024` ("(assumed) any form request but an authenticated import"), `MAX_PASSWORD_LENGTH = 128` ("(assumed) argon2 hashes whatever it is given; this keeps the cost bounded").
- Error: `PasswordTooLongError(SpendTrackerError)` in `domain/errors.py`, message `Password must be at most {MAX_PASSWORD_LENGTH} characters`.
- Template global `min_password_length = MIN_PASSWORD_LENGTH` in `web/templating.py`. The password input gets `data-min-length="{{ min_password_length }}"` through the existing `attrs` argument of the `field` macro, and the hint becomes `At least {{ min_password_length }} characters`.
- No CLI surface change. `reset-password` already prints a `SpendTrackerError` message and exits 1.

## Approach

All request-size logic stays in `web/middleware.py`. `CsrfMiddleware` is already the one place that buffers a form body. `SessionMiddleware` sits outside it, so the logged-in state is known before the body is touched.

1. `middleware.py`
   - `_body_limit(scope, logged_in)` returns `MAX_UPLOAD_BODY_BYTES` for `POST /import` with a session, else `MAX_FORM_BODY_BYTES`. Both names are read as module globals at call time, because existing tests monkeypatch `middleware.MAX_UPLOAD_BODY_BYTES`.
   - `_read_body(receive, limit)` takes the limit as a parameter.
   - In `CsrfMiddleware.__call__`, for unsafe methods, compute the limit first. If `Content-Length` is a digit string over it, send 413 and return without reading. This runs before the token logic, so it covers header-token requests too.
   - When the token comes from the form, buffer with the limit as today, and replay the buffered body.
   - When the token is in the header, wrap `receive` in `_limited(receive, limit)`. It counts bytes and raises `BodyTooLargeError` once the cap is passed.
   - Wrap the downstream `await self.app(...)` in `try/except BodyTooLargeError`. If no response has started (tracked in the `send` wrapper), send the 413 page. Otherwise re-raise.
   - Session-token validation gets one exception. When the request is `POST /login` and the user is logged in, accept either the session token or a valid pre-login double-submit pair (`csrf.tokens_match`). This is because the stale login form carries the cookie token.
   - `SecurityHeadersMiddleware` adds `Cache-Control: no-store` and `Vary: Cookie` unless the path is `/healthz` or under `/static`. A small helper merges `Vary`.
2. `web/routes/auth.py`: at the top of `login()`, if `csrf.current_session(...)` is set, return `RedirectResponse("/dashboard", 303)` before calling `auth.login`, so no attempt is recorded. `login()` stays in `PUBLIC_PATHS`, so the gate does not interfere.
3. `services/sessions.py`: add `prune_expired(session, clock)`, deleting `last_seen_at < now - SESSION_IDLE_DAYS` (no commit). `resolve` treats a session as expired when `age > SESSION_IDLE_DAYS`, so a row exactly at the limit stays valid under `<`. `auth.login` calls it just before `sessions.start`, which commits once. Pruning at login rather than at startup means long-running instances prune too and no `lifespan` change is needed.
4. `services/auth.py`
   - `validate_new_password` also raises `PasswordTooLongError` (checked after the minimum, before the match).
   - `_validate` and `web/routes/settings.py` catch it and show it under the new-password field. `cli.py` already handles `SpendTrackerError`.
   - `create_account` is restructured so the existence check, insert and commit run under a module `threading.Lock` (same pattern as `_attempt_lock`): validate and hash outside the lock, then lock, re-check `account_exists`, add the rows, commit. An `IntegrityError` on commit (another process won) triggers `rollback()` and raises `AccountExistsError`. The route already maps that to 404, and `app.state.account_exists` is set in that path too so the gate stops redirecting.
5. `config.py` `load_secret_key`
   - If the file exists and holds a non-blank key, return it.
   - Otherwise generate a key, write it to `tempfile.mkstemp(dir=data_dir, prefix=".secret_key.")` (0600), flush and `fsync`, then place it.
   - A missing file is placed with `os.link(tmp, path)` and the temp file is unlinked, so a competing process that created the file first keeps its key (a `FileExistsError` means read the winner's key). An empty or blank file is replaced with `os.replace(tmp, path)`.
   - Any exception unlinks the temp file and propagates. Mode is 0600.
6. JS and templates: `app.js` reads `Number(target.dataset.minLength)` (falling back to 12 only if the attribute is missing), computes `const length = [...target.value].length` and uses it for both the check and the text. `setup.html` and `settings/index.html` use the global.
7. ADR-006: append "Addendum 2026-12-21 (T025)" listing the 64 KB form cap, the large cap applying only to authenticated `POST /import`, the 128 password maximum, atomic secret-key write, session pruning at login and `no-store`/`Vary: Cookie`. Earlier text is untouched.

Files: `domain/thresholds.py`, `domain/errors.py`, `web/middleware.py`, `web/routes/auth.py`, `web/routes/settings.py`, `web/templating.py`, `web/templates/auth/setup.html`, `web/templates/settings/index.html`, `web/static/js/app.js`, `services/auth.py`, `services/sessions.py`, `config.py`, `factory/adr/ADR-006-security.md`.

Known limit, stated in the ADR addendum: a multipart import form carries its CSRF token in the body, so the token can only be checked after the body (up to the large cap) is read. Login is checked first, so only an authenticated user can make the server buffer that much. An unauthenticated client cannot.

## Slices

1. Constants and errors: `MAX_FORM_BODY_BYTES`, `MAX_PASSWORD_LENGTH`, `PasswordTooLongError`, with the password-length check in `validate_new_password`, the settings route handler and the template global. Unit tests.
2. Request limits in `CsrfMiddleware` (limit by path and login, declared-length check, `_limited` receive, 413 catch). Integration tests, including the ASGI "receive never called" test.
3. Concurrent set-up: lock and `IntegrityError` handling in `create_account`, with the two-thread test.
4. Atomic secret key in `config.py`, with unit tests added to `tests/unit/test_secret_key.py`.
5. Sessions: `prune_expired` at login, plus `POST /login` while logged in (middleware exception and route redirect). Tests.
6. Caching headers in `SecurityHeadersMiddleware`. Tests on page, export, `/healthz` and static.
7. Template and JS password-length changes. Browser test.
8. More than 500 rows export test.
9. ADR-006 addendum. Then run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 2, 4 | `tests/integration/test_request_limits.py` (new). A 1 MB form body to `/login` and `/setup` gives 413 and no account, session or attempt row. A logged-out `POST /import` with a large declared length: build the ASGI scope by hand against `create_app(...)` and pass a `receive` that raises if called, then assert a 413 response. A header-token POST (`X-CSRF-Token`) with an over-cap form body gives 413. A logged-in `POST /import` between 64 KB and the large cap is not refused. Existing tests in `test_import_routes.py` (413 over the cap, just under the cap) keep passing, and the new tests monkeypatch `middleware.MAX_FORM_BODY_BYTES` where a small cap saves building huge bodies. |
| 3 | Same module: a chunked body (an iterator, so no `Content-Length`) over the cap gives 413 for both a form-token and a header-token request. |
| 4 (largest import) | In the same module, a logged-in import of 24 small PDFs through the fake extractor, plus the existing near-cap test, shows the large cap still applies after login. |
| 5 | `tests/unit/test_secret_key.py` (extended): missing file gives a 0600 key and no leftover temp; an empty and a whitespace-only file are regenerated; an existing key is kept byte for byte; a stale `.secret_key.*` temp file is ignored and not reused; a failed write (`monkeypatch` `os.fsync` raising `OSError`) leaves neither a key nor a temp file; the environment value still wins and makes no file. |
| 6 | `tests/integration/test_setup.py`: two `TestClient`s on one app, tokens fetched first, a `threading.Barrier` releases both posts. Assert the statuses are `{303, 404}`, one `Account` row and 13 `Category` rows. A second test forces the multi-process path by patching `auth.account_exists` through `monkeypatch` to return False once on the losing side (or by pre-creating a conflicting account) and asserts 404, not 500. |
| 7 | `tests/unit/test_auth_validation.py` (or the existing auth unit module): too short, mismatch, exactly 128 accepted, 129 refused with the new message, and the order of checks. `test_setup.py` and `test_settings.py`: the over-long message appears under the field with status 400. `tests/integration/test_cli.py`: `reset-password` with a 129-character password prints the message and exits 1. |
| 8 | `tests/integration/test_setup.py` and `test_settings.py`: the rendered input has `data-min-length="12"` and the hint and Settings sentence still read "At least 12 characters". `tests/integration/test_setup_browser.py` (`@pytest.mark.browser`): 6 emoji shows "At least 12 characters"; 12 emoji shows "12 characters (at least 12)". The existing hint test keeps passing. |
| 9 | `tests/unit/test_sessions.py`: with `FakeClock`, a session idle 31 days is deleted and a 29-day one kept by `prune_expired`. `tests/integration/test_login.py`: log in after advancing the clock past expiry and count `user_session` rows. |
| 10 | `tests/integration/test_login.py`: log in, then post `/login` with the pre-login cookie token (fetched before login) gives 303 to `/dashboard`, the session row count is unchanged and no `LoginAttempt` row exists. A forged token still gives 403. A wrong password while logged in is not counted toward lockout. |
| 11 | `tests/integration/test_cache_headers.py` (new): logged-in `/dashboard`, `/transactions`, an HTMX fragment, `/settings/export.csv`, `/login` and `/setup` carry `Cache-Control: no-store` and `Vary` containing `Cookie`. `/healthz` and `/static/js/app.js` carry neither. A response with an existing `Vary` keeps it and gains `Cookie`. |
| 12 | `tests/integration/test_export_routes.py`: import 520+ generated rows (descriptions `EXAMPLE ITEM 0001` and so on, spread across dates; they fit within the 200-page PDF cap), then fetch the export and assert `len(rows)`, no duplicates, date order and one header line. |
| AT regression | `factory/validate test` runs the whole existing suite, including the F1 acceptance tests and the import tests. |
| 13 | `factory/validate all` (lint incl. import-linter, mypy strict, build, test). |

## Risks

- Moving the 413 check ahead of the token check changes which status a hostile or broken client sees (413 rather than 403) for over-cap bodies. This is intended, and existing CSRF tests use tiny bodies.
- `BaseHTTPMiddleware` wraps exceptions raised from the app, so a `BodyTooLargeError` raised inside the route's body read may surface as a different exception type. Slice 2 must prove this with a test that streams a chunked body into a header-token request, and fall back to raising `HTTPException(413)` from the limited receive if the catch does not work.
- SQLite writers can briefly contend in the two-thread set-up test. `busy_timeout` is 5000 ms and the lock serialises the writes within a process, so flakiness is unlikely, but the test must not use `sleep`.
- `os.link` may be unsupported on some Docker volume filesystems. If it raises `OSError` other than `FileExistsError`, fall back to `os.replace` when the target does not exist. The unit tests cover the normal path.
- The Settings and set-up hint strings are asserted by existing tests ("At least 12 characters"); the templating change keeps the same rendered text.
- Setting `no-store` on every non-static response includes the unauthenticated login and set-up pages. This is a superset of the task's wording and has no functional downside, as those pages hold tokens.

## Decisions

- Password maximum is 128 characters, message `Password must be at most 128 characters` — the PRD sets no maximum, 128 is generous for any passphrase and bounds argon2 work under the 64 KB form cap.
- Form cap is 64 KB, as the task suggests — a login or settings form is a few hundred bytes, so 64 KB leaves room and is far below statement size.
- The large cap applies on `POST /import` only when a session is already resolved — the session middleware runs before CSRF, so no body needs buffering to decide.
- The cap is enforced for header-token requests as well, by a limited `receive` plus a `Content-Length` check — otherwise HTMX posts would escape the cap.
- The multipart import's CSRF token stays in the body, so it is checked after buffering up to the large cap, for logged-in users only — moving it to a header would need JS on a plain form and break the "works without JS" rule.
- Concurrent set-up is handled by a process lock plus an `IntegrityError` to `AccountExistsError` fallback — the lock covers the single-process case the task tests, and the fallback covers a second worker or process.
- Secret key creation uses a temp file and `os.link` for a missing file, and `os.replace` only for a blank file — link never overwrites a key a concurrent process just wrote, which a plain rename would.
- Expired sessions are pruned at login, not startup — it needs no lifespan change and also covers long-running instances.
- A stale `POST /login` while logged in is accepted through the pre-login token and redirected — the page that rendered the form was valid when loaded, and the redirect needs no password check or lockout record.
- `Cache-Control: no-store` and `Vary: Cookie` go on every response except `/healthz` and `/static` — it is simpler than deciding what is "authenticated HTML", it covers HTMX fragments, redirects and the export, and it matches the task's test of "none on /healthz or static".
- The password-length browser check counts code points with `[...value].length` and reads its minimum from `data-min-length` — this matches Python's `len` on the server and removes the second copy of the constant.
