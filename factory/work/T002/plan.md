# Task Plan — T002: Login, sessions, lockout and the auth gate

Task: T002
Run: RUN-2026-12-20-T002-PLAN
Date: 2026-12-20

## Goal

The owner can log in and out. Every page except login, create-account, the forgotten-password page and the health check needs a server-side session that can be ended, and five failed logins lock login for 15 minutes (the lock survives a restart). The logged-in frame shows "Signed in as <username>" and a Log out button.

## Acceptance Criteria

PRD acceptance tests turned on (skip decorator deleted, nothing else touched), all in `tests/acceptance/test_f01_login.py`:

- AT-001 `test_f01_logged_out_dashboard_redirects_to_login`: `GET /dashboard` logged out gives 302/303 with `Location: /login` exactly.
- AT-010 `test_f01_correct_login_lands_on_dashboard`: correct login gives a redirect to `/dashboard`, and `/dashboard` then returns 200.
- AT-011 `test_f01_wrong_login_gives_one_message_for_both_fields`: wrong password and unknown username both show `Invalid username or password`; the user is still logged out.
- AT-012 `test_f01_five_failed_logins_lock_login_for_fifteen_minutes`: after 5 failures even the correct password shows `Too many failed attempts. Try again in 15 minutes.` and no session is made; after `advance(15 min 1 s)` the correct login works.

Refined criteria:

1. Sessions.
   - `st_session` is `HttpOnly`, `SameSite=Lax`, `Path=/`, and `Secure` only when `secure_cookies` is true.
   - It carries `Max-Age` of 30 days.
   - The DB holds only the SHA-256 of the token.
   - A session idle more than 30 days (`FakeClock.advance`) is refused, and its row is deleted.
   - `last_seen_at` is refreshed at most once per 60 s of clock time.
   - Logout deletes the row; replaying the old cookie then redirects to `/login`.
2. Auth gate.
   - Every route is protected unless its path is in the explicit public list: `/healthz`, `/setup`, `/login`, `/login/forgot`. `/static` is a mount and is outside the gate.
   - Logged out gives 303 to `/login`. An HTMX request gets 200 with `HX-Redirect: /login`.
   - `/` redirects to `/dashboard`; `/dashboard` is the dashboard's path.
   - A router added later is protected without doing anything (tested by walking `app.routes`).
   - With no account, the existing setup gate still sends everything to `/setup`.
3. Login form.
   - `GET /login` renders the card "Log in" / "Welcome back.".
   - A logged-in visitor to `/login` is redirected to `/dashboard`.
   - Success gives 303 to `/dashboard` plus the cookie.
   - Failure gives status 400 and re-renders with the alert `Invalid username or password`; the username stays filled, the password never does.
   - The message is identical for an unknown user.
4. Lockout.
   - 5 failures within 15 minutes refuse all attempts, right password included, for 15 minutes from the fifth. The alert is `Too many failed attempts. Try again in 15 minutes.`
   - An attempt made while locked is not checked, not recorded, and does not extend the lock.
   - The lock survives `Site.restart`.
   - The numbers are constants in `domain/thresholds.py`.
5. CSRF.
   - A logged-in page embeds a session-bound token.
   - A logged-in POST without it, or with the pre-login `st_csrf` token, gets 403.
   - Pre-login forms (`/setup`, `/login`) keep the signed double-submit cookie.
6. Frame.
   - The desktop sidebar footer shows `Signed in as <b>owner</b>`, a Log out button (POST `/logout` with CSRF) and the version.
   - The phone drawer shows Signed in as and Log out.
   - At 768 to 1023 px an icon-only Log out button (`aria-label="Log out"`) is shown.
7. Logs.
   - A failed login logs a count-only line (`Failed login attempt`), with no username, password or token. A test captures the logs and asserts that.
8. The login screen matches `login.png` at 1440 and at 390 px in all three states, and `login` moves to DELIVERED in `tests/screens/test_screens.py`.
9. `factory/validate all` passes.

## Design

### UI

Mockup: `factory/design/screens/login.png` and `login.html`. The login page uses the existing `auth.html` card layout, as `/setup` does.

- Template `templates/auth/login.html` extends `auth.html`.
  - Title block "Log in"; `<h1>` "Log in" (`text-xl font-bold`); lead paragraph "Welcome back." in muted text.
  - Alert, when there is an error, directly under the lead: `role="alert"`, danger-soft background (`bg-ui-danger-soft text-ui-danger`), a circle-alert icon and the message, medium weight, `mb-5`. It is a new macro, `macros/alert.html: error_alert(message)`, with an `alert-circle` icon added to `macros/icons.html`. Tokens only.
  - Form `method="post" action="/login"` with hidden `csrf_token`, then `field("username", "Username", autocomplete=username)` and `field("password", "Password", type=password, autocomplete=current-password)`, then a full-width primary button "Log in". Use the same 44 px phone / 40 px desktop sizing as the setup button.
  - No "Forgot your password?" link here: its page and link belong to T003 (the route is only exempted now).
- The lockout state is the same alert with the lockout message. The fields stay usable.
- Frame (`frame.html`, `macros/nav.html`):
  - Add a `logout_form(variant)` macro. It is a POST form to `/logout` with a hidden csrf field and a secondary or ghost "Log out" button. It has `hx-boost` off and no inline script.
  - Sidebar footer, at lg and up: `Signed in as <b>{{ signed_in_username() }}</b>`, then the Log out button, then `Spend Tracker vX.Y.Z`. Show the footer at md as an icon-only button; add a `logout` icon.
  - Phone drawer: the same "Signed in as" line and Log out button under the nav. The version stays at the page bottom.
  - The brand link and the Dashboard nav item point to `/dashboard`; `active` stays `"dashboard"`.
- The Review badge and the other nav targets stay as they are (404 until built).

### HTTP routes

| Route | Method | Auth | Behaviour |
|---|---|---|---|
| `/login` | GET | public | Render the form. Logged in: 303 `/dashboard`. |
| `/login` | POST | public, CSRF (cookie) | Fields `username`, `password`. OK: 303 `/dashboard` with `Set-Cookie st_session`. `InvalidCredentialsError` or `LockedOutError`: re-render with status 400. |
| `/logout` | POST | session, CSRF (session) | Delete the session row, clear the cookie, 303 `/login`. |
| `/` | GET | session | 303 `/dashboard`. |
| `/dashboard` | GET | session | The skeleton empty dashboard (moved from `/`). |

- `web/dependencies.py` gets `require_login`, installed once as `FastAPI(dependencies=[Depends(require_login)])`.
  - It reads `request.scope["route"].path`; if it is in `PUBLIC_PATHS` it returns.
  - Otherwise it needs `request.state.session`. If there is none it raises `LoginRequired`.
  - An app exception handler turns that into `RedirectResponse("/login", 303)`, or `Response(200, headers={"HX-Redirect": "/login"})` when `HX-Request` is present.
- Also add `CurrentSession`, a dependency that returns the `SessionInfo`, for `/logout`.

### Data model (new Alembic revision `0003`, hand-checked after autogenerate)

`user_session` (model `UserSession`):

- `id` integer primary key.
- `account_id` integer, FK to `account.id`, `ondelete="CASCADE"`, not null.
- `token_hash` String(64), unique, not null.
- `csrf_secret` String(64), not null.
- `created_at` and `last_seen_at`, UtcDateTime, not null.
- Index on `last_seen_at` is not needed.

`login_attempt` (model `LoginAttempt`):

- `id` integer primary key.
- `attempted_at` UtcDateTime, not null, indexed.
- Failures only; no username column.

`db/types.py: UtcDateTime(TypeDecorator)` has `impl = DateTime`, rejects naive values on bind, stores naive UTC, and returns timezone-aware UTC. The migration uses `sa.DateTime()`. The existing `test_migrations` model-vs-migration comparison must stay empty.

### CLI

No change (`reset-password` is T003).

## Approach

Keep the layers: `domain` holds the constants, `db` the tables, `services` the use cases, `web` the cookies, middleware and templates.

**Domain.** `thresholds.py` gets:

- `SESSION_IDLE_DAYS = 30`
- `SESSION_REFRESH_SECONDS = 60`
- `LOGIN_MAX_FAILURES = 5`
- `LOGIN_WINDOW_MINUTES = 15`
- `LOGIN_LOCKOUT_MINUTES = 15`

Each has a PRD-name comment. `errors.py` gets `InvalidCredentialsError` (`Invalid username or password`) and `LockedOutError` (`Too many failed attempts. Try again in 15 minutes.`). The message uses the constant.

**Services.**

- `services/sessions.py` is the session lifecycle:
  - `start(session, clock, account_id) -> NewSession(token, csrf_secret)`. The token is `secrets.token_urlsafe(32)`; only its SHA-256 is stored.
  - `resolve(session, clock, token) -> SessionInfo | None`, with `SessionInfo(id, username, csrf_secret, refreshed)`. It returns None for an unknown token. It deletes the row and returns None when `now - last_seen_at > 30 days`. Otherwise it updates `last_seen_at` when at least 60 s old, and sets `refreshed`.
  - `end(session, session_id)`.
  - `end_all(session, except_id=None)` is added now for T003. It is tested here.
- `services/auth.py` gets `login(session, clock, username, password) -> NewSession`:
  1. Prune attempts older than the window.
  2. Count failures in `(now - 15 min, now]`. If there are 5 or more, take the fifth-earliest time `t5`. If `now < t5 + 15 min`, raise `LockedOutError` without checking the password and without recording anything.
  3. Look up the account by the stripped username (exact match). Verify with argon2. For an unknown user, verify against a module-level dummy hash so the timing is similar.
  4. On failure, insert a `login_attempt` row, commit, log `Failed login attempt` at WARNING with no identifiers, and raise `InvalidCredentialsError`.
  5. On success, run `check_needs_rehash` and rehash if needed, call `sessions.start`, commit once and return it.
  - Successful logins do not clear earlier failures.
- Repository helpers (login-attempt counts, session lookup by hash) go in `db/repositories/auth.py` only if they stop being trivial. Plain `select()` in the service is fine for now, since services may import `db`.

**Web.**

- `web/session_middleware.py` holds `SessionMiddleware`, a pure ASGI middleware.
  - It reads the `st_session` cookie and calls `sessions.resolve` through `run_in_threadpool` with a session from `app.state.session_factory`.
  - It stores the `SessionInfo` in `scope["state"]["session"]`.
  - When `refreshed`, it re-emits the same cookie with a fresh `Max-Age` on the response.
  - It is skipped for `/static` and `/healthz` paths, so no DB hit. It is also skipped when the cookie is absent.
  - Order, outermost first: `SecurityHeaders`, `Session`, `Csrf`, `SetupGate`. So in `app.py` it is added after `CsrfMiddleware` and before `SecurityHeadersMiddleware`.
- `web/csrf.py` gets `session_token(app_secret, csrf_secret) = hmac_sha256(app_secret, csrf_secret).hexdigest()`.
  - `token_for_request` returns the session token when `state["session"]` exists, with no cookie needed. Otherwise it keeps today's double-submit behaviour.
  - `CsrfMiddleware`: if `state["session"]` exists, the submitted token must equal `session_token(...)` (`hmac.compare_digest`). Otherwise it uses the existing cookie check.
  - The body-parsing and replay code is unchanged.
- `web/dependencies.py` has `require_login`, `CurrentSession`, `PUBLIC_PATHS` and the `LoginRequired` exception, plus the handler registered in `app.py`.
- `web/routes/auth.py` is a new router with the `/login` and `/logout` handlers.
  - The cookie is set with `response.set_cookie("st_session", token, max_age=30 days, httponly=True, samesite="lax", path="/", secure=settings.secure_cookies)`.
  - Form errors re-render the template with status 400.
- `web/routes/dashboard.py` moves the page to `/dashboard` and adds `GET /` as a redirect.
- `web/templating.py` gets a `signed_in_username()` Jinja global (`pass_context`, reads `request.state.session`).
- `app.py` includes the auth router and passes `dependencies=[Depends(require_login)]`. The composition root still wires only adapters.

**Tests and support** (acceptance assertions are never edited):

- `tests/support/site.py`:
  - `login` does `GET /login`, reads `csrf_token`, and POSTs `/login` without following the redirect.
  - `logout` reads the token from `/dashboard` and POSTs `/logout`.
  - `second_session` returns `Site(TestClient(self.client.app), …)` with empty cookies on the same running app.
  - `restart` calls `app_factory(clock=self.clock)` on the same data dir, copies the cookie jar, and returns a new `Site`. The old app is left to the fixture teardown.
  - `link_target`, `change_password`, `settings` and `update_settings` stay pending (T003).
- `tests/support/browser.py` gets `log_in(page)`.
- Existing tests that assumed an open dashboard are updated to log in first (`site.start()`, `/dashboard`):
  - `test_health.py`: the frame, headers and inline-script tests.
  - `test_csrf.py`: `/_test/echo` and the `hx-headers` token tests use a logged-in session and the session token. The pre-login tests stay as they are.
  - `test_setup.py::test_success_redirects_to_login_and_the_dashboard_opens`: the dashboard redirects to `/login` until logged in.
  - `test_browser_frame.py`: log in first. Its comment about /login being a 404 goes.
- Screens: `test_screens.py` moves `login` into DELIVERED and uses `log_in` for logged-in screens. `dashboard-empty` is at `/dashboard`. The `login` screen is rendered after one failed attempt, so the alert matches the mockup.

## Slices

1. Domain and data: thresholds, the two errors, `db/types.py`, models, migration `0003` (check autogenerate output by hand), and the migration comparison test.
2. Services: `sessions.py` and `auth.login` with lockout, with unit tests on `db_session` and `FakeClock`.
3. Web security plumbing: the `csrf.py` session token, `SessionMiddleware`, `CsrfMiddleware` branch, `require_login` and handler, and `app.py` wiring. Move the dashboard to `/dashboard` and add `/`. Update the existing tests listed above. Do not enable acceptance tests yet.
4. Routes and templates: `routes/auth.py`, `login.html`, the alert macro and icons, the frame footer, drawer and md logout, and the `signed_in_username` global.
5. Test driver: `Site.login`, `logout`, `second_session`, `restart`. Delete the `skip` decorators on the four acceptance tests only: AT-001, AT-010, AT-011, AT-012. Note that `test_f01_correct_login_lands_on_dashboard` and AT-010 are the same test; `test_f01_wrong_login_gives_one_message_for_both_fields` is AT-011.
6. Integration tests: gate, CSRF, cookie flags, idle expiry, logout replay, restart-persistent lockout, no credentials in logs.
7. Screens and browser: `log_in` helper, the DELIVERED entry for `login`, a browser test of the logout button and of the login page without CSP console errors. Run `factory/validate all`, then compare `factory/screens/login.png` and `dashboard-empty.png` with the mockups at both widths.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-001, AT-010, AT-011, AT-012 | The four re-enabled tests in `tests/acceptance/test_f01_login.py`. |
| Session lifecycle (create, hash only, refresh at most once a minute, 30-day idle, end) | `tests/unit/test_sessions_service.py`: `FakeClock` advances of 59 s, 61 s, 30 days and 30 days + 1 s; the stored value is not the token; `end` and `end_all`. |
| Lockout logic | `tests/unit/test_auth_service.py` (login part), table-driven: 4 failures then success; 5 failures then locked; locked attempts are not recorded and do not extend; unlock after 15 min; failures older than 15 min do not count; unknown user is the same error; rehash path. |
| Gate fails closed | `tests/integration/test_auth_gate.py`: a parametrised walk of `app.routes` that checks every route not in `PUBLIC_PATHS` redirects logged out (GET) or is refused. A route added at test time is protected. An HTMX request gets `HX-Redirect`. No account still redirects to `/setup`. `/healthz`, `/static`, `/login` and `/setup` stay reachable. |
| Cookie flags | Integration: `HttpOnly`, `SameSite=lax`, `Path=/`, a 30-day `Max-Age`, no `Secure` by default, and `Secure` with `app_factory(secure_cookies=True)`. |
| Idle expiry and logout replay | Integration: log in, `fake_clock.advance(30 days + 1 s)` then `/dashboard` redirects to `/login`; with 29 days it still works. Logout, then replaying the saved cookie redirects. |
| Lockout survives restart, and a locked-out success does not reset it | Integration: 5 failures, `site.restart()`, correct password still shows the lockout message; a correct attempt while locked does not unlock. |
| CSRF | `test_csrf.py` (updated) plus new logged-in cases: no token gives 403; the pre-login `st_csrf` value gives 403; the session token passes via form and via `X-CSRF-Token`; another session's token gives 403; `POST /logout` without a token gives 403 and the session survives. |
| No credentials in logs | Integration with `caplog`: a failed login whose username and password are distinctive strings; neither appears in any record, and the lockout log has no username either. |
| Login page content and states | Integration: texts, labels (Username, Password), error alert, lockout alert, the username kept and the password never echoed, redirect when already logged in. |
| Frame | Integration: the dashboard shows `Signed in as owner`, a `/logout` form with a csrf field in both the sidebar and the drawer, and `Spend Tracker v…`; no `style=` or inline script on `/login` or `/dashboard`. |
| Migration | The existing model-vs-migration test; new tables checked for `ondelete` and indexes. |
| Browser and screens | `@pytest.mark.browser` test: log in via the form, click Log out, land on `/login`, no console errors. `factory/validate screens` renders `login`, `dashboard-empty`, and `create-account` at 1440 and 390 px. |
| Whole task | `factory/validate all`. |

## Risks

- **CSRF rework could break existing flows.** The pre-login path is untouched, so the new branch is only taken with a valid session. Existing CSRF tests stay as they are, except the ones that used the open dashboard.
- **Extra DB hit on every request.** Single user and SQLite, so it is cheap. The middleware skips `/static`, `/healthz` and requests without the cookie.
- **Datetime handling in SQLite.** Naive/aware mix-ups are a classic bug. The `UtcDateTime` type enforces aware values on write and returns aware values on read, and the unit tests cover the 30-day and 15-minute boundaries.
- **`Site.restart` runs two apps on one SQLite file.** The old app is idle, and the WAL/locking behaviour is the default. If it proves flaky, close the old engine through `app.state` before building the new app.
- **Unmatched URLs.** The gate only covers matched routes, so a logged-out request to a nonexistent path gets 404 rather than a redirect. This leaks nothing.
- **`FastAPI(dependencies=…)` and `request.scope["route"]`.** Verify during slice 3 that routes added after app creation (the `/_test/echo` pattern) inherit the dependency. The test walk in the Test Plan is the guard.

## Decisions

- Lockout is installation-wide: every failed attempt counts, whatever username was typed, and no username is stored — a single-user app, and counting per username would let a typo-ed or invented username dodge the limit.
- Only failures are stored in `login_attempt`; refused-while-locked attempts are neither checked nor recorded, and a success does not clear earlier failures — this matches the PRD's literal "5 failed attempts per 15 minutes" and the task's "not reset by a successful attempt while locked", and keeps the lock from extending.
- The lock window is computed from the fifth-earliest failure in the last 15 minutes (lock until that time + 15 min) — this is "15 minutes from the fifth", and nothing needs a separate lock column.
- Logged-in CSRF token is `HMAC(app secret, session.csrf_secret)`; logged-in requests accept only that; pre-login forms keep the `st_csrf` double-submit cookie — this follows ADR-006 and avoids a stale pre-login token being valid inside a session.
- The auth gate is an app-level dependency with an explicit `PUBLIC_PATHS` list matched on the route's path template — new routers are protected by default (fails closed), as the task notes require.
- `/` stays a route behind the gate and redirects to `/dashboard` (303) — gives a logged-out visitor `/login` straight away.
- Both login failures return status 400 with the alert in the same place — the coding standard says form errors are 400.
- Session cookie has a 30-day `Max-Age`, re-issued whenever `last_seen_at` is refreshed — a browser-session cookie would log the owner out on every browser restart despite the 30-day idle rule.
- Session lifecycle lives in a new `services/sessions.py`; login and lockout stay in `services/auth.py` — T003 reuses `end_all` for change/reset password.
- Timestamps use a `UtcDateTime` TypeDecorator (naive UTC in SQLite, aware UTC in Python) — SQLite drops timezone info, and every later task needs a safe type.
- Username is matched exactly (after stripping) and an unknown user still pays for an argon2 verify against a dummy hash — keeps the response and timing the same for both failure types.
- The "Forgot your password?" link is not on the login page yet — the target page is T003's, and a link to a 404 is worse than none; the route is only exempted from the gate here.
- The `login` screen is rendered in its failed-login state to match `login.png`.
