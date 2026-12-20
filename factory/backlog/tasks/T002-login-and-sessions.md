# T002 — Login, sessions, lockout and the auth gate
Epic: E1
Milestone: M1
Depends on: T001
Size: L
Priority: 20
Acceptance tests: AT-001, AT-010, AT-011, AT-012

## Summary

The user can log in and out. Every page except login, create-account and the forgotten-password help page requires a session, and sessions are server-side so they can be ended. Five failed logins lock login for 15 minutes.

Design: `factory/design/screens/login.png`

## Scope

In scope:
- **Sessions** (ADR-006): `user_session` table (SHA-256 of a random token, CSRF secret, `created_at`, `last_seen_at`) via a new Alembic revision. Cookie `st_session`: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when `SPEND_TRACKER_SECURE_COOKIES=true`. Idle expiry 30 days, refreshed at most once a minute, using the injected `Clock`. Logout deletes the row. CSRF tokens become session-bound for logged-in pages.
- **Auth gate**: a dependency on every router except `/login`, `/setup`, `/login/forgot` (page itself is built in T003, the exemption is made here), `/healthz` and `/static`. Not logged in redirects to `/login` (HTMX requests get `HX-Redirect`). `/` redirects to `/dashboard`; `/dashboard` is the dashboard's canonical path (the skeleton page moves there).
- **Login page and form**: `GET/POST /login`; success redirects to `/dashboard`; failure shows `Invalid username or password` with no hint which was wrong (same message for an unknown user).
- **Lockout**: `login_attempt` table; 5 failures within 15 minutes refuse further attempts for 15 minutes from the fifth, showing `Too many failed attempts. Try again in 15 minutes.` in the same alert. Stored in the database. The numbers are constants in `domain/thresholds.py`. Failed attempts are logged without usernames or passwords.
- **Frame**: sidebar footer shows `Signed in as <username>` and a Log out button (POST, CSRF) on desktop and in the phone drawer, as in the design.
- **Screens**: `tests/screens/test_screens.py` logs in before rendering logged-in screens (a helper in `tests/support/`), and the `dashboard-empty` screen still renders. The `login` screen moves to DELIVERED.
- **Driver**: implement `Site.login`, `Site.logout`, `Site.start`, `Site.second_session` (a new client with its own cookies on the same app) and `Site.restart` (a new app on the same data directory; the cookies are copied over).

Out of scope: change password and reset (T003), any other page.

## Acceptance Criteria

- [ ] AT-001, AT-010, AT-011 and AT-012 are enabled (skip decorator deleted, nothing else changed) and pass.
- [ ] The login page matches `login.png` in layout, components and states (error alert, lockout alert, normal) at desktop and phone width.
- [ ] Integration tests: every existing route (dashboard, health excepted) redirects to `/login` when logged out; a state-changing route without a CSRF token returns 403; the session cookie has the right flags; an idle session older than 30 days (via `FakeClock.advance`) is refused; logout invalidates the cookie server-side (replaying it fails).
- [ ] The lockout survives an app restart (`Site.restart`) and is not reset by a successful login attempt made while locked.
- [ ] Logs from a failed login contain no username or password (tested).
- [ ] `factory/validate all` passes.

## Notes

- The auth gate must fail closed: a new router added later is protected unless it is explicitly exempted.
- The sidebar's Review badge and other nav targets that are not built yet keep returning 404, as in the skeleton.
