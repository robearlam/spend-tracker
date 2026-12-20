# Task Plan — T003: Settings, change password and forgotten password

Task: T003
Run: RUN-2026-12-20-T003-PLAN
Date: 2026-12-20

## Goal

The user can open Settings to see the app version and database summary, change their currency and date format, and change their password. A forgotten password is recovered from the machine running the app: the login page links to a help page, and `spend-tracker reset-password` sets a new password, clears the lockout and logs every session out.

## Acceptance Criteria

Acceptance tests turned on (skip decorator deleted, nothing else changed), all in `tests/acceptance/test_f01_login.py`:
- AT-013 `test_f01_change_password_needs_the_current_one`
- AT-014 `test_f01_change_password_logs_out_other_sessions`
- AT-015 `test_f01_forgotten_password_help_page_shows_the_command`
- AT-017 `test_f01_reset_password_refuses_mismatched_passwords`
- AT-018 `test_f01_reset_password_refuses_short_passwords`

`test_f01_reset_password_command_sets_a_new_password` (AT-016) stays skipped: it needs the transactions list (T006). The Feature 1 currency and date-format display tests stay skipped for T006 too.

Refined criteria:
1. `GET /settings` (logged in) renders in the shared frame with the Settings item active and these cards in order: About (Version `v<package version>`; Database `N transactions · <first date> – <last date>` in the account's date format, or `No transactions yet`; Upgrading text from the mockup), Display (Currency and Date format selects pre-selected from the account, Save), Export (button present but disabled until T013), Change password (Current, New, Confirm new; hint `At least 12 characters`; Change password button), Session (30-day sentence and a Log out POST form).
2. Saving Display stores currency and date format, redirects 303 to `/settings?saved=display`, and the page shows a success message. Stored amounts and dates never change. Invalid values re-render with `Choose a currency` / `Choose a date format` (400).
3. Choosing a currency pre-fills the date format (existing `app.js` hooks), unless the user chose a format by hand. `date_format_set_by_user` is stored; once true it stays true.
4. Change password with a wrong current password re-renders Settings (400) with `Current password is incorrect` under Current password and changes nothing. A new password under 12 characters shows `Password must be at least 12 characters`; a mismatched confirmation shows `Passwords don't match`. Nothing changes in either case. Check order: current, length, match.
5. Successful change redirects 303 to `/settings?saved=password`, keeps the current session, deletes every other session, and the new password works while the old one does not. A wrong current password does not count toward the login lockout.
6. `/login` has a `Forgot your password?` link with `href="/login/forgot"`. `GET /login/forgot` (public, no login needed) shows `docker compose exec app spend-tracker reset-password` and the command for outside Docker (`spend-tracker reset-password`), plus a way back to log in.
7. `spend-tracker reset-password [--username]` (reads `SPEND_TRACKER_DATA_DIR`): runs migrations, then with an account: prompts twice with `getpass.getpass` (no echo); `Password must be at least 12 characters` or `Passwords don't match` goes to stderr, exit 1, password unchanged; success sets the hash, deletes all login attempts and all sessions, prints `Password reset. All sessions have been logged out.` and returns 0. `--username` first prints `Username: <name>`. No account: `No account exists yet. Open the app in a browser to create one.` on stderr, exit 1, no prompt. Bad usage is argparse's exit 2. Passwords are never printed or logged.
8. Every new POST route (`/settings`, `/settings/password`) returns 403 without a CSRF token; every new route redirects a logged-out visitor to `/login` (except `/login/forgot`, which is public).
9. The `settings` screen moves to DELIVERED in `tests/screens/test_screens.py` and matches `settings.png` at 1440 px; at 390 px the layout is one column with no horizontal scroll and 44 px controls.
10. `factory/validate all` passes (lint, mypy strict, import-linter layers, build, tests).

## Design

### UI (`factory/design/screens/settings.png`, no phone mockup)
- Page `web/templates/settings/index.html` extends `frame.html`, `active = "settings"`, inner wrapper `mx-auto flex w-full max-w-190 flex-col gap-5` (760 px, like `imports/done.html` does for 960). `<h1>` `Settings`, `text-2xl font-bold`.
- Cards use the import-page card classes: `rounded-lg border border-ui-border bg-ui-surface p-6 shadow-sm`; card title `h2` at `--text-md` bold; muted `text-sm` paragraphs. No hex, no `style=`, no inline script.
- About: `<dl>` grid `grid-cols-[160px_1fr]` on md, stacked on phone; version chip in `font-mono font-semibold bg-ui-surface-muted rounded-sm px-2`.
- Display (not in the mockup; added per the design standard, above Export): two `select_field`s (Currency, Date format) side by side from md, using `data-currency-select` / `data-date-format-select`, plus the hidden `data-date-format-flag` input initialised from the stored flag; right-aligned secondary `Save` button.
- Export: title, the mockup sentence, and a disabled secondary button with the download icon and `Export all transactions as CSV` (`disabled aria-disabled="true"`). T013 replaces it with a link.
- Change password: `md:grid-cols-3` fields via the `field` macro (`current_password`, `new_password` with `live=true` hint and `data-password-input`, `confirm_new_password`), autocomplete `current-password` / `new-password`, errors via the macro's `error`; right-aligned primary `Change password` (40 px desktop, 44 px phone).
- Session: sentence plus a `Log out` secondary button in its own POST form to `/logout` with the CSRF token (the frame's `logout_form` macro is the sidebar/drawer variant; add a small `button` variant or inline the form).
- Success feedback: new `success_alert(message)` macro in `macros/alert.html` (positive-soft background, check icon, `role="status"`) at the top of the page for `?saved=display` (`Settings saved`) and `?saved=password` (`Password changed. Other sessions were logged out.`); any other value shows nothing.
- `auth/login.html`: under the form, a centred `Forgot your password?` link to `/login/forgot`.
- `auth/forgot.html` extends `auth.html` (card like login, `max-w-100`; use `max-w-110` if the command wraps badly): title `Forgot your password?`, short explanation (reset is done from the machine running the app, no email), two labelled mono code blocks (`docker compose exec app spend-tracker reset-password`; `spend-tracker reset-password`), a note that `--username` also prints the username and that no data is lost, and a `Back to log in` link.

### HTTP routes
| Method and path | Auth | CSRF | Success | Failure |
|---|---|---|---|---|
| GET `/settings` | login | n/a | 200 page; `?saved=` | logged out: 303 `/login` |
| POST `/settings` | login | yes | 303 `/settings?saved=display` | 400 page with field errors |
| POST `/settings/password` | login | yes | 303 `/settings?saved=password` | 400 page with field errors; form values for passwords are never echoed |
| GET `/login/forgot` | public (already in `PUBLIC_PATHS`) | n/a | 200 | n/a |

Form fields: `/settings` takes `currency`, `date_format`, `date_format_set_by_user`; `/settings/password` takes `current_password`, `new_password`, `confirm_new_password`. `csrf_token` hidden in every form.

### Data model
No schema change and no Alembic revision: `account.currency`, `date_format` and `date_format_set_by_user` exist. Sessions and login attempts are existing tables.

### CLI surface
`spend-tracker reset-password [--username]` as in criterion 7. Prompts: `New password: ` and `Confirm new password: `. Exit codes 0 / 1 / 2.

## Approach

Keep every rule in `services/`; routes only parse forms, call one service and render.

- `domain/errors.py`: add `IncorrectPasswordError` with message `Current password is incorrect` and `NoAccountError` with message `No account exists yet. Open the app in a browser to create one.` Reuse `PasswordTooShortError`, `PasswordMismatchError` and `InvalidAccountDetailsError`.
- `services/auth.py`: factor the password length/match check out of `_validate` into `validate_new_password(password, confirm)` (raises the two existing errors, short first). Add `change_password(session, current_session_id, current, new, confirm)`: load the one account, verify the current password (`IncorrectPasswordError` otherwise), validate the new one, store the new argon2 hash, call `sessions.end_all(session, except_id=current_session_id)`, which commits once so the hash and the session deletion land in one commit. Add `reset_password(session, new, confirm) -> str` (returns the username): `NoAccountError` if none, validate, set the hash, delete every `LoginAttempt` row, delete every session, commit once. Add `account_username(session) -> str | None` for the CLI. Log only `Password changed` / `Password reset` (no username, no values).
- `services/settings.py` (new): `SettingsView` frozen dataclass (username, currency, date_format, date_format_set_by_user, transaction_count, first_date, last_date) from `get_settings(session)` using a `select(func.count(), func.min(Transaction.date), func.max(Transaction.date))` aggregate (effective `date`); `update_display(session, *, currency, date_format, date_format_set_by_user)` validates with `is_currency` / `DATE_FORMATS` (raising `InvalidAccountDetailsError` with `Choose a currency` / `Choose a date format`), applies the sticky flag rule (stored flag OR submitted flag OR `date_format != default_date_format(currency)`), commits once.
- `web/form_options.py` (new): move `CURRENCY_OPTIONS` and `DATE_FORMAT_OPTIONS` out of `routes/setup.py`; setup and settings import them.
- `web/routes/settings.py` (new): the three settings routes above using `SessionDep` and `CurrentSession`; `routes/auth.py` gets `GET /login/forgot`. Register the new router in `app.py` (`include_router(settings.router)`). No middleware change: `/settings` is protected by the default gate and CSRF covers the POSTs.
- `cli.py`: add the `reset-password` subparser and `_reset_password(settings, show_username)`. It builds the engine, runs `upgrade_head`, opens a `SessionFactory` session, calls `auth.account_username` / `auth.reset_password`, and disposes the engine in a `finally`. It calls `getpass.getpass(...)` through the module (`import getpass`) so the acceptance test's monkeypatch takes effect. `SpendTrackerError` is caught and its `message` printed to stderr with return 1.
- Tests support: implement `Site.change_password`, `Site.settings`, `Site.update_settings`, `Site.link_target` in `tests/support/site.py` (contracts in their docstrings), and add `link_href(html, text)` to `tests/support/html.py`.
- Layers: `web` imports only `services`; `cli` may import `services` and `db`; no new dependency.

## Slices

1. Domain and services: the two new errors; `validate_new_password`, `change_password`, `reset_password`, `account_username` in `services/auth.py`; new `services/settings.py`; unit tests for all of them.
2. CLI: `reset-password` subcommand, with integration tests (mismatch, short, success, `--username`, lockout cleared, no account, password never printed). Turn on AT-017 and AT-018.
3. Forgot-password page: `GET /login/forgot`, `auth/forgot.html`, the login-page link, `Site.link_target` and `link_href`. Turn on AT-015.
4. Form options module and Settings route: move the option lists, add `routes/settings.py`, `settings/index.html`, `success_alert` macro, router registration; `Site.settings` and `Site.update_settings`; route integration tests for the page and Display save.
5. Change password: `POST /settings/password`, `Site.change_password`, route integration tests. Turn on AT-013 and AT-014.
6. Screens and browser: add `settings` to `DELIVERED` / seed handling in `tests/screens/test_screens.py` (remove it from `PENDING`), browser tests for the currency prefill on Settings and the phone layout; compare `factory/screens/settings.png` with the mockup and adjust classes.
7. Run `factory/validate all` and fix anything it reports.

## Test Plan

Unit (`tests/unit/`, `db_session` fixture and `FakeClock`):
- `test_auth_service.py` additions: `change_password` wrong current (`IncorrectPasswordError`, hash unchanged), too short, mismatch, success (new hash verifies, old does not, other sessions deleted, the given session kept); wrong current adds no `LoginAttempt` row. `reset_password`: no account, short, mismatch, success clears attempts and all sessions, returns the username.
- `test_settings_service.py` (new): `get_settings` with and without transactions (count, first and last date); `update_display` stores values, rejects unknown currency and format, flag rule table (prefilled stays false, hand-chosen true, differing from suggestion true, true never reverts), amounts untouched.

Integration (`tests/integration/`):
- `test_settings.py` (new): GET `/settings` shows the version, selected currency and format, every card heading and the disabled export button; logged out redirects to `/login` (GET and both POSTs); both POSTs return 403 without a CSRF token; Display save redirects and shows the success text, invalid currency gives 400 with the message; password form errors show each PRD message and change nothing; success keeps the cookie session working and a second client is sent to `/login`; saved query values other than the two whitelisted show no message.
- `test_login.py` addition: the login page link text and `href`; `/login/forgot` is reachable logged out and shows both commands.
- `test_cli.py` additions (use `site` plus `monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", ...)` and the allowed `getpass.getpass` monkeypatch): mismatch, too short, success (new password logs in, old does not), `--username` prints `Username: owner` first, five failed logins then reset clears the lockout, all sessions deleted, no account message and exit 1, and `capsys` output never contains either password.
- `test_browser_frame.py` or a new `test_settings_browser.py` (`@pytest.mark.browser`): on `/settings`, choosing USD sets the date format to `MM/DD/YYYY`; after choosing a format by hand, a new currency leaves it; a page opened with a stored hand-set flag does not prefill; at 390 px the password inputs are stacked, at least 44 px tall and the page does not scroll horizontally; no CSP console errors.

Acceptance: AT-013, AT-014, AT-015, AT-017, AT-018 as listed above, using `Site.change_password`, `Site.link_target` and the CLI (`main([...])`) only through their public contracts.

Screens: `factory/validate screens` renders `settings` (seeded history, logged in) to `factory/screens/settings.png`; compare with the mockup.

## Risks

- `getpass` must be called as `getpass.getpass(...)`; `from getpass import getpass` would bypass the acceptance test's monkeypatch.
- `sessions.end_all` commits itself, so the password-hash change has to be made before the call and rely on that single commit. Do not add a second commit.
- The CLI and the running app share the SQLite file; WAL mode and the 5 s busy timeout already cover a brief concurrent write.
- Several forms on the Settings page each carry a `csrf_token`; `form_value` returns the first, and all are identical (session-bound), so the driver still works.
- The settings page shows the account's date range in the stored date format using the existing `date` filter; if no transactions exist the Database row must not call the filter with `None`.
- Moving the option lists out of `routes/setup.py` must not change the create-account page (its integration and browser tests guard that).
- The mockup has no phone view; the phone layout is derived from the design standard (one column, 44 px targets, version at page bottom comes from the frame).

## Decisions

- A wrong current password on Settings does not count toward the login lockout — the caller is already authenticated and the lockout (ADR-006) guards the login form only.
- Settings saves redirect (303) to `/settings?saved=display` or `?saved=password` and the page shows a success alert for those two whitelisted values — no toast infrastructure exists yet and post/redirect/get is the design standard.
- The Display card's Save button is secondary (outline) so Change password stays the one primary button in the view, as in the mockup.
- `date_format_set_by_user` is sticky on Settings: stored value OR submitted flag OR a format differing from the currency's suggestion sets it true; it is never reset to false — same rule as create-account, so the prefill JS from T001 is reused unchanged.
- The Export card is rendered with a disabled, `aria-disabled` button until T013 supplies `/settings/export.csv` — the task allows it to be inert and the layout must match `settings.png`.
- `reset-password` checks an account exists before prompting (stderr message, exit 1), validates too-short before mismatch (same order as create-account), writes errors to stderr, and `--username` is a boolean flag printing `Username: <name>` first — matches the design standard CLI section.
- Move the currency and date-format select option lists from `routes/setup.py` to `web/form_options.py` so Settings and Setup share them — avoids one route importing another and duplicating the lists.
- AT-016 (reset keeps transactions) stays skipped for T006; T003 enables the five other pending Feature 1 password tests by deleting their skip decorators only.
