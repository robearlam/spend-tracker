# Task Plan — T001: First-run account creation and CSRF

Task: T001
Run: RUN-2026-12-20-T001-PLAN
Date: 2026-12-20

## Goal

On a fresh install every URL (except `/healthz` and `/static`) leads to a one-time `/setup` page where the user picks a username, a password (12+ characters), a currency and a date format; once the account exists `/setup` is 404. The task also lays the security base later forms rely on: CSRF middleware (signed double-submit cookie), the app secret key, argon2id password hashing, the 13 default categories, and the pure currency, money and date-format code.

## Acceptance Criteria

PRD acceptance tests turned on (delete the `skip` decorator only, assertions untouched, in `tests/acceptance/test_f01_login.py`):

- AT-002 `test_f01_fresh_install_redirects_to_create_account_then_404`: `GET /dashboard` on a fresh install is a 302/303 with `location == "/setup"`; after `site.create_account()`, `GET /setup` is 404.
- AT-006 `test_f01_date_format_follows_currency_until_set_by_hand` (browser): on `/setup`, USD gives `MM/DD/YYYY`, GBP gives `DD/MM/YYYY`; after setting `YYYY-MM-DD` by hand, EUR leaves it. Skips locally without Chromium; must pass in CI.
- AT-008 `test_f01_short_password_is_refused`: password `short` shows `Password must be at least 12 characters`, no account created, `/setup` still 200.
- AT-009 `test_f01_mismatched_confirmation_is_refused`: shows `Passwords don't match`, no account, `/setup` still 200.

Further criteria:

1. Any POST, PUT, PATCH or DELETE without a valid CSRF token gets 403 (missing, wrong, unsigned or tampered token; token not matching the cookie). A valid token in the `csrf_token` form field or the `X-CSRF-Token` header passes. GET and HEAD never need a token and write nothing to the database.
2. `<body>` carries `hx-headers` with `X-CSRF-Token`, so HTMX requests are covered.
3. Passwords are stored as argon2id hashes (`$argon2id$...`). The secret key file is created in the data dir with mode 0600 on first start, reused afterwards, and `SPEND_TRACKER_SECRET_KEY` overrides it. The secret value never appears in logs (tested with `caplog` over a full setup request).
4. A fresh database has 0 categories; after account creation it has the 13 default categories in PRD order, colour index 1 to 13, sort order 1 to 13, with `is_other` true only on Other.
5. Fields on the page are labelled Username, Password, Confirm password, Currency (options like `AUD - Australian dollar`, AUD pre-selected, all 30 currencies) and Date format (`DD/MM/YYYY`, `MM/DD/YYYY`, `YYYY-MM-DD`). Errors appear as red hint text under the relevant field with status 400; passwords are never echoed back.
6. Money formatting unit tests cover AUD, USD, GBP, EUR, JPY and KRW (no decimals), thousands separators, negatives with the real minus sign (`−$15.00`), and zero.
7. Unit tests cover the default date format per currency and format and parse of the three date formats.
8. The `create-account` screen moves from PENDING to DELIVERED in `tests/screens/test_screens.py` and renders; it matches `create-account.png` at 1440 px, and at 390 px it has no horizontal overflow.
9. `factory/validate all` passes (lint including `lint-imports`, mypy strict, build, test, screens).

## Design

### UI (mockup: `factory/design/screens/create-account.png` and `.html`)

- New layout `templates/auth.html` extending `base.html`: full-height centred column, gap 24 px; brand (32 px teal square icon plus "Spend Tracker", reuse the `brand` macro in `macros/nav.html` where it fits), card (`max-w` 440 px, width 100% on a phone, surface, 1 px border, `--radius-lg`, `--shadow-md`, padding 32 px), then `Spend Tracker vX.Y.Z` footer in subtle text. All colours and sizes come from token-backed classes already in `frontend/app.css`; no hex values, no `style=`.
- `templates/auth/setup.html`: `h1` "Create your account"; lead "This is a one-time setup. Spend Tracker has a single account: yours."; info panel "Your transactions stay on this server. Nothing is sent anywhere else." (surface-muted); then fields in this order: Username, Password (hint "At least 12 characters", JS turns it into "16 characters (at least 12)" with a green tick while valid), Confirm password (hint "Type the same password again"), Currency, Date format; full-width primary "Create account" button, 40 px high.
- Fields come from a new macro `templates/macros/field.html` (`field(name, label, type, value, error, hint)` plus `select_field`): label above, 40 px input, `--color-border-strong` border, focus = accent border and `--focus-ring`, hint 12 px, error hint in danger colour (`text-error`) with the PRD wording and `aria-describedby`/`aria-invalid` set. Use daisyUI `input`/`select`.
- Currency `<select name="currency">`: each `<option value="USD" data-date-format="MM/DD/YYYY">USD - US dollar</option>`, AUD selected unless a submitted value is re-rendered. Date format `<select name="date_format">` with the three formats, preselected to the chosen currency's default.
- Hidden inputs: `csrf_token`, `date_format_set_by_user` (starts empty).
- JS (`static/js/app.js`, served locally, no inline script): on `change` of Date format set `date_format_set_by_user` to `true`; on `change` of Currency, if that flag is not `true`, set Date format to the selected option's `data-date-format`; on `input` of Password update the length hint. Code is generic (`[data-currency-select]`, `[data-date-format-select]`, `[data-password-hint]`) so T003's Settings page can reuse it.
- Phone (under 768 px): card takes the page width with 16 px page padding; inputs and button 44 px high.

### HTTP routes and forms

| Route | Behaviour |
|---|---|
| `GET /setup` | No account: 200 form. Account exists: 404. |
| `POST /setup` | Form fields `username`, `password`, `confirm_password`, `currency`, `date_format`, `date_format_set_by_user`, `csrf_token`. Success: 303 to `/login` (T002 delivers `/login`; until then it falls through to the setup gate's 404/other handling, see Risks). Validation error: 400, form re-rendered with values (not passwords) and hints. Account exists: 404. |
| every other URL except `/healthz`, `/static/*` | No account: 303 to `/setup` (GET, HEAD and POST alike, after CSRF checking). |

User-facing messages (exact): `Password must be at least 12 characters`, `Passwords don't match`, `Username is required`, `Username must be 64 characters or fewer`, `Choose a currency`, `Choose a date format`. Check order: username, password length, confirmation, currency, date format; the first failing field per field is shown (all field errors are collected and shown together, one per field).

### CSRF

- Cookie `st_csrf`: value `<nonce>.<hmac_sha256(secret_key, nonce)>` hex digest, `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when `settings.secure_cookies`. The form and header token is that same value (signed double submit). Accept when the submitted token equals the cookie value (`hmac.compare_digest`) and its signature verifies.
- The cookie is issued only when a page actually renders a token (the `csrf_token()` template global), so API-ish GETs such as `/healthz` and static files never set it.

### Data model

Migration `0002_create_category.py` (hand-reviewed autogenerate): table `category` with `id` PK, `name` String(64) not null, `name_key` String(64) not null unique (lower-cased name, case-insensitive uniqueness per ADR-004), `colour_index` Integer not null, `sort_order` Integer not null, `is_other` Boolean not null. Model `Category` in `db/models.py`. No data in the migration (defaults are code, ADR-004). `account` already has everything else.

### Domain surface

- `domain/errors.py`: `SpendTrackerError(Exception)` with `message`; subclasses `PasswordTooShortError`, `PasswordMismatchError`, `InvalidAccountDetailsError` (carries `field_errors: dict[str, str]`), `AccountExistsError`.
- `domain/currencies.py`: `@dataclass(frozen=True, slots=True) Currency(code, name, symbol, decimals)`; `CURRENCIES` (the 30 codes of the intake, in that order); `get_currency(code)`; `currency_label(c)` returns `AUD - Australian dollar`; `DATE_FORMATS = ("DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD")`; `default_date_format(code)`; `DEFAULT_CURRENCY = "AUD"`.
- `domain/money.py`: `format_money(amount_minor: int, currency: Currency) -> str`.
- `domain/dates.py`: `format_date(d: date, fmt: str) -> str`, `parse_date(text: str, fmt: str) -> date` (ValueError on mismatch; four-digit years only).
- `domain/categories.py`: `DefaultCategory(key, name)` frozen dataclass and `DEFAULT_CATEGORIES` (13, PRD order; stable snake_case keys such as `groceries`, `other`); `OTHER_KEY = "other"`.
- `domain/thresholds.py`: keep `MIN_PASSWORD_LENGTH`; add `MAX_USERNAME_LENGTH = 64  # (assumed) matches the account.username column`.

### Services surface (`services/auth.py`)

- `account_exists(session: Session) -> bool`
- `create_account(session, *, username, password, confirm_password, currency, date_format, date_format_set_by_user) -> AccountSummary` (frozen dataclass: `username`, `currency`, `date_format`). Validates, hashes with a module-level `argon2.PasswordHasher()` (defaults, argon2id), inserts the account and the 13 categories, commits once. A second call raises `AccountExistsError`. Logs only `Account created` (no username).
- `services/session.py`: `from sqlalchemy.orm import Session as Session` so `web/` can type a request-scoped session without importing sqlalchemy (see Decisions).

## Approach

1. **Secret key** in `config.py`: `load_secret_key(settings: Settings) -> str` returns `settings.secret_key.get_secret_value()` if set, else reads `data_dir/secret_key`, else generates `secrets.token_urlsafe(48)` and writes it with `os.open(..., O_WRONLY | O_CREAT | O_EXCL, 0o600)` (falling back to reading if another process won the race). Called once in `create_app` after the engine creates the data dir; stored on `app.state.secret_key`. `config` is the lowest layer so this stays import-clean. Never logged; `Settings` already uses `SecretStr`.
2. **CSRF** in `web/csrf.py` (token create/verify helpers, pure) and `web/middleware.py` (`CsrfMiddleware`, a pure ASGI middleware, not `BaseHTTPMiddleware`, because it must read the form body and then replay it to the route). For unsafe methods it reads the `X-CSRF-Token` header; if absent and the content type is form (urlencoded or multipart) it buffers the body, parses it with Starlette's `Request.form()` to get `csrf_token`, then replays the buffered body through a wrapped `receive`. Mismatch returns a 403 HTML page ("Your session expired or the form was invalid. Go back and try again."). It stores the verified or newly generated token in `scope["state"]`; a response wrapper appends `Set-Cookie` only when a new token was generated and used. `web/templating.py` registers `csrf_token` as a Jinja `pass_context` global reading it from the request.
3. **Setup gate** in `web/middleware.py` (`SetupGateMiddleware`, `BaseHTTPMiddleware`, no body reads): paths `/healthz`, `/static` and `/setup` pass; for anything else, if no account exists, return 303 to `/setup`. It asks `services.auth.account_exists` through `request.app.state.session_factory()`; once true the result is cached on `app.state` (an account is never deleted), so steady state costs no query. Middleware order outermost to innermost: security headers, CSRF, setup gate.
4. **Route** `web/routes/setup.py`: `GET` and `POST /setup`. `web/dependencies.py` provides `get_session` (opens `app.state.session_factory`). The route parses `Form(...)`, calls `auth.create_account`, catches `SpendTrackerError` and re-renders `auth/setup.html` with status 400; on `AccountExistsError` or an existing account raises `HTTPException(404)`; sets `app.state.account_exists = True` after success. It renders currency options and defaults from `domain/currencies`.
5. **Skeleton changes**: `base.html` body gets `hx-headers` (`{"X-CSRF-Token": "<token>"}`, produced via `tojson` so it is escaped; the `<body>` tag already exists in the base, so the frame inherits it). Register the router and middlewares in `create_app`.
6. **Import-linter**: the existing "Web never touches the database" contract is a `forbidden` contract, which also flags indirect chains (`web` to `services` to `db`). If `factory/validate lint` reports that, add `allow_indirect_imports = true` to that contract: the intent of ADR-002 is that `web/` has no direct imports of `db`, `pdf` or `sqlalchemy`, and the direct rule stays enforced. This is the only config change; no new dependencies (argon2-cffi is already present).
7. **Existing tests that assume an account-free dashboard** (`tests/integration/test_health.py`, `tests/integration/test_browser_frame.py`, the `dashboard-empty` screen) now hit the setup gate first. They create the account first (`site.create_account()` for HTTP tests; a browser helper for the others). Assertions are not weakened.
8. **Driver** (`tests/support/site.py`): implement `Site.create_account`: `GET /setup`, read the hidden `csrf_token` with a new helper `form_value(html, name)` in `tests/support/html.py` (HTMLParser based, no regex), POST the fields (`confirm_password` = `confirm` or `password`; `date_format` None means `default_date_format(currency)`), no redirect following, return the response. `login`, `start`, etc. stay pending (T002).

## Slices

1. **Domain code with unit tests**: `errors.py`, `currencies.py`, `money.py`, `dates.py`, `categories.py`, threshold constant. Tests first for each.
2. **Secret key**: `config.load_secret_key` plus unit tests (generated, mode 0600, reused, env override) and wiring in `create_app`.
3. **Data and service**: `Category` model and migration `0002`; `services/session.py`; `services/auth.py`; add the `db_session` fixture to `tests/conftest.py` (temp SQLite migrated with `upgrade_head`); unit tests for validation, hashing, categories, single account.
4. **CSRF**: `web/csrf.py`, `CsrfMiddleware`, `csrf_token` global, `hx-headers` in `base.html`; integration tests against a tiny test-only POST route added by the test through `app.post` on the app returned by `create_app` (allowed: it is a route, not an internal stub), plus the 403 test on `/setup`.
5. **Setup gate and `/setup` route**, `dependencies.py`, `auth.html`, `setup.html`, `macros/field.html`, `dashboard` unaffected. Fix up existing tests (item 7 above). Run `factory/validate lint` and apply the import-linter note if needed.
6. **Front end**: JS for date format, password hint; `factory/validate build`.
7. **Driver and acceptance**: `Site.create_account`, `form_value` helper (with a unit test in `test_html_helpers.py`), delete the four `skip` decorators (AT-002, AT-006, AT-008, AT-009), browser `create_account` helper in `tests/support/browser.py`.
8. **Screens**: add `create-account` to DELIVERED (path `/setup`, rendered before any account exists) and keep `dashboard-empty` with an account created first; remove it from PENDING; compare with `create-account.png`; add a browser test for the 390 px no-overflow check.
9. `factory/validate all`; fix lint, types, hygiene.

## Test Plan

| Criterion | Test |
|---|---|
| AT-002, AT-008, AT-009 | The three acceptance tests, enabled as is. |
| AT-006 | The browser acceptance test, enabled as is (CI has Chromium). |
| 1 CSRF | `tests/integration/test_csrf.py`: POST `/setup` with no cookie and no token, token without cookie, cookie without token, mismatched token, tampered signature, a token signed with another secret: all 403 and no account created. Valid form token passes; valid `X-CSRF-Token` header passes with a form-less body; PUT, PATCH and DELETE on a test route also 403 without a token; `GET /setup` makes no database rows; `/healthz` and `/static` set no `st_csrf` cookie; cookie flags `HttpOnly`, `SameSite=lax`, and `Secure` when `secure_cookies`. |
| 2 hx-headers | `GET /setup` body contains `hx-headers` whose `X-CSRF-Token` equals the cookie value. |
| 3 secrets | `tests/unit/test_secret_key.py` (mode `0o600` via `stat`, stable across two calls, env override, a file is not created when the env var is set); `tests/unit/test_auth_service.py` (hash starts with `$argon2id$`, verifies, not the plain password); `tests/integration/test_setup.py::test_secret_and_password_never_logged` using `caplog` at DEBUG. |
| 4 categories | `tests/unit/test_auth_service.py`: 0 before, 13 after in PRD order with colour and sort indexes and exactly one `is_other`; `tests/unit/test_categories.py` for the default list and unique keys; `tests/integration/test_migrations.py` (existing) proves migration 0002 matches the model. |
| 5 form | `tests/integration/test_setup.py`: fresh install redirect for GET, HEAD and POST on arbitrary URLs; `/healthz` and `/static/...` exempt; 404 for GET and POST after creation; labelled fields via `get_by_label`-equivalent HTML parse; AUD preselected; 30 options with the `CODE - Name` label; each error message and status 400 with value retention and no password in the HTML; duplicate submit gives 404; `date_format_set_by_user` rule. |
| 6 money | `tests/unit/test_money.py` table-driven: AUD, USD, GBP, EUR `1234.56`; JPY and KRW rounding to 0 decimals (123456 gives `¥1,235`); `1500` hundredths-by-100 cases; thousands separators up to millions; `-1500` gives `−$15.00`; zero gives `$0.00` and `¥0`; letter-ending symbols get a space. |
| 7 dates | `tests/unit/test_currencies.py` (30 currencies, JPY and KRW 0 decimals, default format per currency for USD, JPY, CNY, KRW and a sample of others); `tests/unit/test_dates.py` (format and parse round trip for the three formats, 3 April 2026 gives `04/03/2026` for `MM/DD/YYYY` and `03/04/2026` for `DD/MM/YYYY`, leap day, invalid input and wrong separator raise). |
| 8 screens | `tests/screens/test_screens.py` `create-account` (light, 1440), plus a browser test in `tests/integration/test_setup_browser.py`: console and CSP errors empty, 390 px viewport has `scrollWidth <= innerWidth`, password hint updates, and the Create account button is keyboard reachable. |
| 9 | `factory/validate all`. |

## Risks

- **Redirect after success points at `/login`, which T002 delivers.** Until then `/login` is a 404 (the gate only intercepts when no account exists). Acceptance tests do not follow it. T002 supplies the page; recorded so Build does not invent a stand-in.
- **CSRF for multipart uploads (T005):** reading the token from a body means buffering up to 24 x 10 MB. Mitigation for T005: allow the token as a query-string parameter on the upload action, or cap buffering; out of scope here, the middleware keeps token extraction in one function so it can change.
- **import-linter indirect-import rule** may force `allow_indirect_imports = true` on the web contract (slice 5). A direct import of sqlalchemy or db from `web/` must still fail lint.
- **Existing tests that expected an account-free dashboard** are edited to set up an account first; reviewers should confirm no assertion was relaxed.
- argon2 default parameters make each service test around 50 ms; acceptable. Do not lower cost parameters, even in tests.
- The skeleton serves the dashboard at `/` (not `/dashboard`); AT-002 hits `/dashboard`, which has no route yet, so the redirect must come from the gate before routing (it does).

## Decisions

Each is also added to the decision log.

1. CSRF cookie is set on a GET only when the page renders a token; "a GET sets no state" is read as no database or server-side state, since a double-submit token needs a cookie.
2. CSRF is a pure ASGI middleware that buffers and replays the body so the `csrf_token` form field and the `X-CSRF-Token` header both work without per-route code.
3. `web/` types its session through `services/session.py` re-exporting `Session`, and the web import-linter contract may need `allow_indirect_imports = true`; direct imports stay forbidden.
4. The setup gate caches "account exists" on `app.state` once true, since the account is never deleted.
5. Money stays integer hundredths for every currency; zero-decimal currencies (JPY, KRW) round half away from zero to whole units when formatted.
6. Currency symbols: `$` for AUD, USD, NZD and CAD (the PRD's examples use `$` for AUD); `€`, `£`, `¥` (JPY and CNY), `₩`, `₹`, `₪`, `₺`, `฿`, `₱`; `S$`, `HK$`, `NT$`, `MX$`, `R$`; letter symbols (`CHF`, `kr`, `R`, `RM`, `Rp`, `zł`, `Kč`, `Ft`, `AED`) get a space before the amount.
7. `date_format_set_by_user` is true when the posted flag is `true` or the chosen format differs from the currency's default; the no-JS case therefore still records a deliberate choice.
8. Validation errors: collected per field, status 400, passwords not echoed; extra messages `Username is required`, `Username must be 64 characters or fewer`, `Choose a currency`, `Choose a date format` (PRD is silent).
9. The `category` table has `name_key` (lower-cased, unique) for case-insensitive uniqueness, per ADR-004; defaults inserted by the service with stable keys held in `domain/categories.py`.
10. The secret key loader lives in `config.py` (lowest layer, plain file IO) and is called from `create_app`.
11. Existing skeleton tests that load `/` set up an account first rather than exempting `/` from the setup gate.
12. After successful setup the route redirects (303) to `/login`; T002 delivers that page.
