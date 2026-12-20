# ADR-006: Authentication, sessions and web security

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The app holds personal financial data and will be published for anyone to self-host. The PRD requires: no default credentials, argon2id, sessions invalidated on logout and on password change/reset, 30-day idle expiry, CSRF on every state-changing request, a 5-in-15-minutes lockout, strict security headers with a CSP that allows no inline scripts and no third-party origins, PDF-only uploads checked by content (10 MB, 24 files), no sensitive data in logs, non-root container, `pip-audit` and `bandit` in CI. It does not prescribe the mechanisms.

## Decision

- **Passwords:** `argon2.PasswordHasher()` defaults (argon2id), with `check_needs_rehash` on login. Minimum length and messages from `domain/thresholds.py` and the PRD.
- **Sessions: server-side.** Cookie `st_session` holds a random `secrets.token_urlsafe(32)`; the `user_session` table stores its SHA-256 and `last_seen_at`. Cookie flags: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when `SPEND_TRACKER_SECURE_COOKIES=true`. Expired after 30 days idle (checked and `last_seen_at` refreshed on each request, at most once a minute). Logout deletes the row; password change deletes all other rows; `reset-password` deletes all rows.
- **Auth gate:** a dependency on every router except `/login`, `/setup` (create account), `/login/forgot` and `/static`. No account: every URL redirects to `/setup`; account exists: `/setup` returns 404; not logged in: redirect to `/login` (HTMX requests get `HX-Redirect`).
- **CSRF:** synchronizer token. Each session row has a CSRF secret; pre-login pages use a signed double-submit cookie `st_csrf` (HMAC-SHA256 with the app secret). Middleware rejects any `POST/PUT/PATCH/DELETE` without a matching token with 403. Forms carry a hidden `csrf_token`; HTMX sends `X-CSRF-Token` via `hx-headers` on `<body>`.
- **Lockout:** `login_attempt` rows; 5 failures within 15 minutes refuse further attempts for 15 minutes from the 5th failure, with `Too many failed attempts. Try again in 15 minutes.` Stored in the database so restarts don't reset it; `reset-password` clears it.
- **Headers** (middleware on every response, including errors and static files): `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`. Templates contain no `style=` attributes and no inline scripts (Chart.js sets styles through the CSSOM, which CSP allows).
- **Uploads:** at most 24 files, 10 MB each (checked while reading, aborting early); a file is accepted only if it starts with `%PDF-` and pdfplumber opens it; parsing has a page cap (200) and a per-file time limit. Bytes stay in memory and are dropped after parsing.
- **Secret key:** `SPEND_TRACKER_SECRET_KEY` or the generated `secret_key` file in the data dir (ADR-004). Never logged.
- **Logging:** stdlib `logging` to stdout, configured in `app.py`; log messages name counts and IDs, never descriptions, amounts, usernames or passwords. Uvicorn access logs are kept (paths only; no query strings with data are used).
- **Output and queries:** Jinja2 autoescape on (default for `.html`); `|safe` is forbidden in templates except for the server-generated SVG icon macro; all queries through the ORM or bound parameters.
- **Supply chain:** `pip-audit` in CI on the locked requirements; `bandit -r src --severity-level high` in `lint`.

## Consequences

- Every state-changing route needs the CSRF token; integration tests assert a 403 without it.
- Server-side sessions make "log out everywhere else" a single delete.
- A strict `style-src 'self'` means any dynamic colour or width must be a class or set through JS, never an attribute; the design's progress bars use a small JS helper reading `data-percent`.

## Alternatives Considered

- **Starlette `SessionMiddleware` (signed cookie):** cannot invalidate other sessions. Rejected.
- **fastapi-users / Authlib:** built for multi-user and OAuth; far more than one local account needs. Rejected.
- **A CSRF library (starlette-csrf, fastapi-csrf-protect):** small, but our own middleware is short, testable and fits server-side sessions. Rejected.
- **slowapi for rate limiting:** IP-based and in memory; the PRD's lockout is per account and must survive restarts. Rejected.
- **`style-src 'unsafe-inline'`:** weaker policy just to allow style attributes. Rejected.
