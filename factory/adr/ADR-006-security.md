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

## Addendum 2026-12-21 (T025)

Hardening of request limits, first-run set-up, sessions and caching. Earlier text is unchanged.

- **Body caps:** every `POST/PUT/PATCH/DELETE` is limited to `MAX_FORM_BODY_BYTES` (64 KB). The large `MAX_UPLOAD_BODY_BYTES` (24 files at 10 MB plus 1 MB) applies only to `POST /import` from a logged-in session; a logged-out import gets the 64 KB cap. A declared `Content-Length` over the cap is refused with 413 before any body is read, whatever the content type or where the CSRF token travels. A body with no or a wrong length is cut off with 413 as soon as the bytes read pass the cap, both while the middleware buffers a form to find its token and while a route reads a body whose token came in the `X-CSRF-Token` header.
- **Known limit:** a multipart import carries its CSRF token in the body, so the token can only be checked after the body (up to the large cap) is read. The session is checked first, so only an authenticated user can make the server buffer that much; an unauthenticated client cannot.
- **Password maximum:** `MAX_PASSWORD_LENGTH` is 128 characters (`Password must be at most 128 characters`), enforced for create account, change password and `reset-password`. argon2 hashes whatever it is given, so the cap bounds the cost.
- **Set-up:** the first account is created under a process lock, and a unique-username conflict from another process is reported as the same "account exists" 404, never a 500. Two simultaneous first set-ups end as one account.
- **Secret key file:** written to a temporary file in the data dir (mode 0600, synced) and put in place atomically. A missing file is linked into place so a key another process just wrote is never overwritten; an empty file is replaced; an existing key is never changed.
- **Sessions:** logging in deletes every session idle for longer than 30 days. A login form posted while already logged in (a stale tab) is accepted on its pre-login token and answered with a redirect to the dashboard, with no new session and no recorded attempt.
- **Caching:** every response except `/healthz` and `/static` carries `Cache-Control: no-store` and `Vary: Cookie` (appended to any existing `Vary`), so no page, fragment, redirect, export or token-bearing form is stored by a browser or proxy.
