# T001 — First-run account creation and CSRF
Epic: E1
Milestone: M1
Depends on: None
Size: L
Priority: 10
Acceptance tests: AT-002, AT-006, AT-008, AT-009

## Summary

On a fresh install every URL leads to a one-time create-account page where the user picks a username, a password (12 characters or more), a currency and a date format. After that the page is 404. This task also lays the security base every later form relies on: CSRF protection, the app secret, password hashing, and the currency and date-format domain code.

Design: `factory/design/screens/create-account.png`

## Scope

In scope:
- **CSRF** (ADR-006): middleware that returns 403 for any POST, PUT, PATCH or DELETE without a matching token. Pre-login pages use a signed double-submit cookie `st_csrf` (HMAC-SHA256 with the app secret); a `csrf_token` template helper and hidden field; `hx-headers` carrying `X-CSRF-Token` on the frame's `<body>` so HTMX requests are covered. Session-bound tokens come in T002.
- **App secret**: `SPEND_TRACKER_SECRET_KEY`, or a generated `secret_key` file (mode 0600) in the data directory on first start (ADR-004). Never logged.
- **Passwords**: `services/auth.py` creates the account and hashes with argon2id (`argon2-cffi` defaults). Messages `Password must be at least 12 characters` and `Passwords don't match`; the limit is `MIN_PASSWORD_LENGTH` in `domain/thresholds.py`.
- **Currencies and formats** (pure, unit-tested): `domain/currencies.py` with the 30 currencies of the intake (AUD, USD, EUR, GBP, NZD, CAD, JPY, CNY, KRW, CHF, SEK, NOK, DKK, SGD, HKD, INR, ZAR, BRL, MXN, PLN, CZK, HUF, THB, MYR, IDR, PHP, AED, ILS, TRY, TWD): code, name, symbol, decimals (0 for JPY and KRW), and the default date format (`MM/DD/YYYY` for USD; `YYYY-MM-DD` for JPY, CNY, KRW; `DD/MM/YYYY` otherwise). `domain/money.py` formats integer minor units: symbol before the amount, English separators, a real minus sign (`−$15.00`). `domain/dates.py` formats and parses the three date formats.
- **Migration** for what this task adds: the `category` table, and the account-creation service inserts the 13 default categories (colour index 1 to 13 in order, sort order, `is_other` on Other). Defaults are code (`domain/categories.py`), not a migration (ADR-004).
- **Routes**: `GET /setup` and `POST /setup`; while no account exists every other URL (except `/healthz` and `/static`) redirects to `/setup`; once an account exists `/setup` returns 404. The form has fields labelled Username, Password, Confirm password, Currency (options like `AUD - Australian dollar`, AUD pre-selected) and Date format. Errors appear as red hint text under the field (design).
- **Front end**: a small JS module served locally that fills the Date format field when Currency changes, unless the user has changed Date format by hand (then it stays). No inline scripts.
- **Driver**: implement `Site.create_account` (reads the CSRF token from the form, posts it) in `tests/support/site.py`. `Site.start` also needs T002; AT-002, AT-006, AT-008 and AT-009 use only what this task builds.

Out of scope: login and sessions (T002), the Settings page (T003), any use of the currency outside the create-account page (T005 onwards).

## Acceptance Criteria

- [ ] AT-002, AT-006, AT-008 and AT-009 are enabled (skip decorator deleted, nothing else changed) and pass. AT-006 needs Chromium; where it is not installed it skips locally and must pass in CI.
- [ ] The create-account page matches `create-account.png` in layout, components and states at desktop and phone width (the `create-account` screen is moved from PENDING to DELIVERED in `tests/screens/test_screens.py` and renders).
- [ ] A POST without a valid CSRF token returns 403 (integration test on `/setup`); a GET sets no state.
- [ ] Passwords are stored as argon2id hashes; the secret key file is created with mode 0600 and its value never appears in logs (tested).
- [ ] Money formatting has unit tests for: AUD, USD, GBP, EUR, JPY and KRW (no decimals), thousands separators, negative amounts with the minus sign, zero.
- [ ] The default date format per currency, and the three date formats (parse and format, two-digit years out of scope here), have unit tests.
- [ ] A fresh database has the 13 default categories after the account is created and none before.
- [ ] `factory/validate all` passes.

## Notes

- `Site.create_account` must post what a browser would: the field names are free to choose, but the driver and the template must agree.
- Keep the form's `confirm_password` field name: `tests/support/docker.py` (T014) posts it.
- The skeleton's `account` table already has `currency`, `date_format` and `date_format_set_by_user`.
