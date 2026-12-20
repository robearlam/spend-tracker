# Build Record — T001: First-run account creation and CSRF

Task: T001
Run: RUN-2026-12-20-T001-BUILD
Commit: d0e4e8d

## Summary

Implemented every slice of the plan in order.

- Domain: `errors.py`, `currencies.py` (30 currencies, default date format per currency), `money.py` (`format_money`, real minus sign, zero-decimal rounding half away from zero), `dates.py` (format and strict parse of the three formats), `categories.py` (13 defaults with stable keys), `MAX_USERNAME_LENGTH` in `thresholds.py`.
- Secret key: `config.load_secret_key` (env override, else `data_dir/secret_key` created with `O_EXCL` and mode 0600, reused afterwards), called once from `create_app` and stored on `app.state.secret_key`.
- Data and service: `Category` model, migration `0002_create_category`, `services/session.py`, `services/auth.py` (argon2id hashing, validation collected per field, one account, 13 categories inserted, one commit, logs only `Account created`).
- CSRF: `web/csrf.py` (signed double-submit token), pure ASGI `CsrfMiddleware` (reads the `X-CSRF-Token` header, else buffers and replays a urlencoded or multipart body to read `csrf_token`; cookie is set only when a page renders a token), `csrf_token()` Jinja global, `hx-headers` on `<body>`.
- Setup gate and route: `SetupGateMiddleware` (caches "account exists" on `app.state`), `GET` and `POST /setup`, `web/dependencies.py`, `auth.html`, `auth/setup.html`, `macros/field.html` (`field`, `select_field`), a `check` icon.
- Front end: `static/js/app.js` suggests the date format when the currency changes until the date format is set by hand, and updates the password length hint. Generic data attributes so T003 can reuse it.
- Tests: `Site.create_account`, `form_value`, `labels`, `select_options`, `tag_attribute` and `element_ids` HTML helpers, the `db_session` fixture, `secure_cookies` on `app_factory`, a browser `create_account` helper. Existing skeleton tests (`test_health`, `test_browser_frame`, the `dashboard-empty` screen) create an account first with no assertion relaxed.
- Screens: `create-account` moved from PENDING to DELIVERED (`/setup`, rendered before any account exists). I read `factory/screens/create-account.png` next to `factory/design/screens/create-account.png`: layout, spacing, tokens and states match. The mockup's filled-in values and focus ring are demonstration states; the page also has the Currency and Date format fields the task requires and the mockup omits. The 390 px no-overflow and 44 px button checks are in `tests/integration/test_setup_browser.py`.
- `/login` is a 404 until T002; a successful setup redirects to it (303), as planned.

## Files Changed

Source (`src/spend_tracker/`):
- `app.py` (middleware, router, secret key), `config.py` (`load_secret_key`)
- `db/models.py` (`Category`), `db/migrations/versions/0002_create_category.py`
- `domain/errors.py`, `currencies.py`, `money.py`, `dates.py`, `categories.py` (new), `thresholds.py`
- `services/auth.py`, `services/session.py` (new)
- `web/csrf.py`, `web/dependencies.py`, `web/routes/setup.py` (new), `web/middleware.py`, `web/templating.py`
- `web/templates/base.html`, `auth.html`, `auth/setup.html`, `macros/field.html`, `macros/icons.html`
- `web/static/js/app.js`

Config: `pyproject.toml` (only `allow_indirect_imports = true` on the web import-linter contract), `factory/backlog/acceptance.toml` (four tests enabled).

Tests:
- New: `tests/unit/test_money.py`, `test_currencies.py`, `test_dates.py`, `test_categories.py`, `test_secret_key.py`, `test_auth_service.py`; `tests/integration/test_csrf.py`, `test_setup.py`, `test_setup_browser.py`
- Changed: `tests/acceptance/test_f01_login.py` (four skip decorators deleted, nothing else), `tests/conftest.py`, `tests/support/site.py`, `html.py`, `browser.py`, `tests/unit/test_html_helpers.py`, `tests/integration/test_health.py`, `test_browser_frame.py`, `tests/screens/test_screens.py`

No CI workflow changes. No new dependencies.

## Validation Evidence

Final run of `factory/validate all` (after the fixes below): RESULT PASS (5/5).

| Command | Result |
|---|---|
| `factory/validate lint` | PASS (ruff, ruff format, lint-imports 4 contracts kept, bandit, repo hygiene) |
| `factory/validate typecheck` | PASS (mypy strict, 75 source files) |
| `factory/validate build` | PASS (CSS and 2 vendored files) |
| `factory/validate test` | PASS: 171 passed, 77 skipped (pending acceptance tests of later tasks), 0 failed |
| `factory/validate screens` | PASS: 2 passed (`create-account`, `dashboard-empty`), 17 skipped (pending screens) |

Validate-fix rounds (2 of 3): round 1 fixed a wrong option-attribute spacing in `macros/field.html` (test failure), ruff S105/S106/SIM905/RUF043/E501 findings and two mypy errors; round 2 turned up the import-linter finding below. The Chromium browser tests (AT-006, `test_setup_browser.py`, frame test, screens) ran here, they were not skipped.

Import-linter: the "Web never touches the database or PDF adapter" contract flagged indirect web to services to db chains, so I set `allow_indirect_imports = true` on it, as the carry-forward said. Direct imports of `db`, `pdf` and `sqlalchemy` from `web/` are still forbidden.

## Acceptance Tests Enabled

Skip decorator deleted (assertions untouched) and `enabled = true` in `factory/backlog/acceptance.toml`:

- AT-002 `test_f01_fresh_install_redirects_to_create_account_then_404`: passes
- AT-006 `test_f01_date_format_follows_currency_until_set_by_hand` (browser): passes
- AT-008 `test_f01_short_password_is_refused`: passes
- AT-009 `test_f01_mismatched_confirmation_is_refused`: passes

## Assumptions and Follow-ups

- Decisions logged: `allow_indirect_imports` on the web contract; the browser frame test registers its console listener after account creation, because the redirect to `/login` is a 404 until T002 and Chromium logs that as a console error (the dashboard assertions are unchanged).
- Currency symbols and names follow the plan's decision 6; names such as "UAE dirham" and "New Taiwan dollar" are my wording (the PRD gives only the codes).
- `confirm_password` is the form field name (kept for `tests/support/docker.py`).
- T002 must supply `/login` (setup redirects there) and may bind CSRF tokens to the session.
- T005 (multipart upload) should revisit body buffering in `CsrfMiddleware`; token extraction is in one function (`_form_token`).

## Standards Additions

- `data-testid`: none added.
- Cookie `st_csrf` (HttpOnly, SameSite=lax, Path=/, Secure when `secure_cookies`), form field `csrf_token`, header `X-CSRF-Token`.
- Hooks for the front-end helpers: `data-currency-select`, `data-date-format-select`, `data-date-format-flag`, `data-password-input`, `data-password-hint`, `data-hint-icon`, `data-hint-text`, `data-date-format` on currency options.
- Files: `web/csrf.py`, `web/dependencies.py` (`SessionDep`), `services/session.py` (web's session type), `templates/auth.html` (pre-login layout), `templates/macros/field.html`.
- Test helpers: `tests/support/html.py` (`form_value`, `labels`, `select_options`, `tag_attribute`, `element_ids`), `tests/support/browser.py:create_account`, `app_factory(secure_cookies=...)`.
