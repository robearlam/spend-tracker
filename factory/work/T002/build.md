# Build Record — T002: Login, sessions, lockout and the auth gate

Task: T002
Run: RUN-2026-12-20-T002-BUILD-2 (fix pass)
Date: 2026-12-20

## Fix pass (QA Issue 1: concurrent logins bypassed the lockout)

`auth.login` read the failures, checked `is_locked`, ran the slow argon2 verify and only then recorded the failure, so concurrent requests could all pass the check. Now the prune, the lockout check and the recording of this attempt happen together under a process-wide `threading.Lock` (`_attempt_lock`), before the password check. If the password is right the just-recorded attempt is deleted in the same commit that starts the session. Semantics are unchanged: locked attempts are not recorded and a success does not clear earlier failures. The lock assumes one server process (single-user app).

Files changed: `src/spend_tracker/services/auth.py`, `tests/unit/test_auth_service.py` (new `test_concurrent_wrong_logins_check_at_most_five_passwords`: 12 simultaneous wrong logins on separate sessions give exactly 5 checked, 7 locked and 5 stored attempts), `factory/work/T002/build.md`.

`factory/validate all` after the fix: **RESULT: PASS (5/5)**: lint, typecheck, build PASS; test 440 passed, 73 skipped; screens 3 passed, 16 skipped. One validate-fix round (import order in the new test). The sections below describe the first pass; its test count is superseded by this one.

## Summary

Built all seven slices of the plan.

- **Data and domain.**
  - New thresholds and the two errors (`InvalidCredentialsError`, `LockedOutError`).
  - `UtcDateTime` column type, `UserSession` and `LoginAttempt` models, Alembic revision `0003`.
- **Services.**
  - `services/sessions.py`: start, resolve with 30-day idle expiry and a 60 s refresh, end, end_all.
  - `auth.login`: lockout, argon2 verify (dummy hash for an unknown user), rehash, one commit.
  - `domain/lockout.py`: the pure lockout rule.
- **Web.**
  - `SessionMiddleware` (pure ASGI); `st_session` cookie with a 30-day `Max-Age`, re-issued on refresh.
  - The CSRF middleware takes the session-bound HMAC token when logged in and keeps the double-submit cookie before login.
  - `require_login` is installed as an app-wide dependency with `PUBLIC_PATHS` (`/healthz`, `/setup`, `/login`, `/login/forgot`).
  - `LoginRequired` gives 303 to `/login`, or 200 with `HX-Redirect` for HTMX.
  - Routes: `/login` (GET, POST), `/logout`, `/` (redirect), `/dashboard`.
- **UI.**
  - `auth/login.html`, an `error_alert` macro and the `alert-circle` and `logout` icons.
  - Frame: "Signed in as" with Log out in the sidebar (icon-only below lg) and in the phone drawer.
  - Nav and brand point at `/dashboard`.
- **Tests.**
  - `Site.login`, `logout`, `second_session` and `restart`.
  - Unit tests for sessions, lockout and login; integration tests for the gate, login, cookie, CSRF, frame, restart and logs; a migration check; browser tests.
  - Existing tests that assumed an open dashboard now log in first.
- **Screens.** `login` is DELIVERED, rendered after one failed attempt. `dashboard-empty` is at `/dashboard` after login. Both match their mockups at 1440 px. Only `login` (1440) has a mockup; there is no phone login mockup.

Two deviations from the plan, both recorded as decisions:

1. The lockout is a replay over the last 30 minutes of failures (`domain/lockout.py`). The plan's "fifth-earliest in the last 15 minutes" would unlock early when failures were spread across the window. Rows older than window + lockout (30 min) are pruned, not just older than the window.
2. The Log out control follows the mockup (an inline underlined button beside the username on desktop) rather than a ghost button.

## Files Changed

Source:
- `src/spend_tracker/domain/thresholds.py`, `domain/errors.py`, `domain/lockout.py` (new)
- `src/spend_tracker/db/types.py` (new), `db/models.py`, `db/migrations/versions/0003_create_sessions.py` (new)
- `src/spend_tracker/services/sessions.py` (new), `services/auth.py`
- `src/spend_tracker/web/session_middleware.py` (new), `web/csrf.py`, `web/middleware.py`, `web/dependencies.py`, `web/templating.py`
- `src/spend_tracker/web/routes/auth.py` (new), `web/routes/dashboard.py`
- `src/spend_tracker/app.py`
- Templates: `auth.html`, `auth/login.html` (new), `frame.html`, `macros/nav.html`, `macros/icons.html`, `macros/alert.html` (new)

Tests and support:
- `tests/support/site.py`, `tests/support/browser.py`
- `tests/acceptance/test_f01_login.py` (skip decorators removed from four tests only)
- `tests/unit/test_sessions_service.py` (new), `tests/unit/test_lockout.py` (new), `tests/unit/test_auth_service.py`
- `tests/integration/test_auth_gate.py` (new), `tests/integration/test_login.py` (new)
- `tests/integration/test_health.py`, `test_csrf.py`, `test_setup.py`, `test_browser_frame.py`, `test_migrations.py`
- `tests/screens/test_screens.py`

Factory: `factory/backlog/acceptance.toml` (four tests enabled), `factory/work/T002/build.md`.

## Validation Evidence

`factory/validate all`, last run after the final change: **RESULT: PASS (5/5 passed)**

| Command | Result |
|---|---|
| `factory/validate lint` (ruff, format, lint-imports 4 kept 0 broken, bandit, hygiene) | PASS |
| `factory/validate typecheck` (mypy strict, 110 files) | PASS |
| `factory/validate build` | PASS |
| `factory/validate test` | PASS: 439 passed, 73 skipped (all pending PRD acceptance tests of later tasks) |
| `factory/validate screens` | PASS: 3 passed (`create-account`, `login`, `dashboard-empty`), 16 skipped as pending |

Validate-fix rounds: 3. Each failed on lint or typecheck only (a Yoda comparison, a re-export, formatting). Browser tests ran, since Chromium is available here.

Screens compared: `factory/screens/login.png` against `login.png`, and `dashboard-empty.png` against its mockup, both at 1440 px. They match in layout, alert, field sizes and sidebar footer. The mockup's four dashed placeholder boxes under the dashboard card are not part of this task, and the screen was already without them.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f01_login.py`, skip decorator deleted and assertions untouched. `enabled = true` is set in `factory/backlog/acceptance.toml`.

- AT-001 `test_f01_logged_out_dashboard_redirects_to_login`
- AT-010 `test_f01_correct_login_lands_on_dashboard`
- AT-011 `test_f01_wrong_login_gives_one_message_for_both_fields`
- AT-012 `test_f01_five_failed_logins_lock_login_for_fifteen_minutes`

## Assumptions and Follow-ups

- This FastAPI version holds included routers lazily, so `app.routes` does not list their routes. The gate walk test uses `fastapi.routing.iter_route_contexts`. `scope["route"].path` carries the effective path, so `PUBLIC_PATHS` matches correctly.
- `/login/forgot` is only exempted from the gate. Its page and the "Forgot your password?" link belong to T003.
- `Site.link_target`, `change_password`, `settings` and `update_settings` stay pending for T003. `end_all` is built and unit tested for T003's use.
- A logged-in POST to `/login` is refused (403) because logged-in requests accept only the session token. Visiting `/login` while logged in redirects to `/dashboard`, so this does not arise in normal use.
- Unmatched URLs return 404 when logged out (no route, so no gate), as the plan's Risks note.
- No CI workflow changes.

### Standards Additions

- Public-path list: `PUBLIC_PATHS` in `web/dependencies.py`. Every new route is protected unless it is added there.
- Cookie `st_session` (HttpOnly, SameSite=Lax, 30-day Max-Age); logged-in CSRF token is `HMAC(app secret, session.csrf_secret)`.
- Logged-in pages use the same `csrf_token` form field name and `X-CSRF-Token` header as before.
- Template block `card_width` in `auth.html` for the width of an auth card; `macros/alert.html: error_alert(message)` for form-level errors.
- Log line `Failed login attempt` (WARNING, no identifiers); `Login refused while locked`.
- Table names `user_session` and `login_attempt`.
