# Build Record: T003

Task: T003 (Settings, change password and forgotten password)
Run: RUN-2026-12-20-T003-BUILD
Commit: 718b021

## Summary

Implemented all seven plan slices.

- **Services.** `services/auth.py` gained `validate_new_password`, `change_password`, `reset_password` and `account_username`. The new `services/settings.py` has `get_settings` and `update_display`. `domain/errors.py` gained `IncorrectPasswordError` and `NoAccountError`.
- **CLI.** `spend-tracker reset-password [--username]` calls `getpass.getpass` through the module, so the acceptance monkeypatch applies. It runs migrations first. Errors go to stderr with exit 1.
- **Web.** The new Settings page has About, Display, Export (disabled button), Change password and Session cards. Routes are `GET /settings`, `POST /settings` and `POST /settings/password`. `GET /login/forgot` is public, and the login page links to it.
- **Option lists.** `web/form_options.py` now holds the currency and date-format option lists that `routes/setup.py` used to own.
- **Tests support.** `Site.change_password`, `Site.settings`, `Site.update_settings` and `Site.link_target` are implemented. `link_href` was added to `tests/support/html.py`.
- **Screens.** `settings` moved from PENDING to DELIVERED in `tests/screens/test_screens.py`. It renders after the design history is seeded.

Carry-forwards honoured:
- `getpass.getpass(...)` is used, not `from getpass import getpass`.
- `change_password` sets the new hash and then calls `sessions.end_all(except_id=...)`. That call commits once, so there is no second commit.
- `reset_password` deletes login attempts and sessions and commits once.

## Files Changed

Source:
- `src/spend_tracker/domain/errors.py` (two new errors)
- `src/spend_tracker/services/auth.py`
- `src/spend_tracker/services/settings.py` (new)
- `src/spend_tracker/cli.py`
- `src/spend_tracker/app.py` (registers the settings router)
- `src/spend_tracker/web/form_options.py` (new)
- `src/spend_tracker/web/routes/settings.py` (new)
- `src/spend_tracker/web/routes/setup.py` (imports the moved lists)
- `src/spend_tracker/web/routes/auth.py` (`GET /login/forgot`)
- `src/spend_tracker/web/templates/settings/index.html` (new)
- `src/spend_tracker/web/templates/auth/forgot.html` (new)
- `src/spend_tracker/web/templates/auth/login.html` (forgot link)
- `src/spend_tracker/web/templates/macros/alert.html` (`success_alert`)
- `src/spend_tracker/web/templates/macros/icons.html` (`download` icon)

Tests:
- `tests/acceptance/test_f01_login.py` (skip decorators deleted from five tests, nothing else changed)
- `tests/support/site.py`
- `tests/support/html.py`
- `tests/screens/test_screens.py`
- `tests/unit/test_auth_service.py`
- `tests/unit/test_settings_service.py` (new)
- `tests/integration/test_settings.py` (new)
- `tests/integration/test_settings_browser.py` (new)
- `tests/integration/test_cli.py`
- `tests/integration/test_login.py` (the login page now shows the forgot link, so the old "link is absent" assertion was replaced)

Backlog: `factory/backlog/acceptance.toml` (five tests set to `enabled = true`).

CI: no change.

## Validation Evidence

`factory/validate all` (final run, RESULT: PASS, 5/5):

| Command | Result |
|---|---|
| `factory/validate lint` | PASS: ruff, ruff format, lint-imports (4 contracts kept, 0 broken), bandit, repo hygiene clean |
| `factory/validate typecheck` | PASS: mypy strict, no issues in 129 source files |
| `factory/validate build` | PASS: CSS and vendored JS built |
| `factory/validate test` | PASS: 653 passed, 63 skipped (pending acceptance tests for later tasks), 0 failed |
| `factory/validate screens` | PASS: 8 passed, 11 skipped (pending screens) |

I ran `factory/validate all` twice. The first run failed on two ruff findings, two mypy errors and three test failures, all in this task's new tests. I fixed them in one round, and the second run passed.

Screenshot check: I compared `factory/screens/settings.png` with `factory/design/screens/settings.png`. The layout, card order, spacing, About rows, password fields, primary button and Session card match.

Intentional differences:
- The Display card is not in the mockup. The plan adds it, above Export.
- The Export button is disabled, as the plan decided, until T013.
- The Database row shows the seeded fictional history, not 3,912 transactions.

## Acceptance Tests Enabled

Skip decorator deleted and `enabled = true` set in `factory/backlog/acceptance.toml`:
- AT-013 `test_f01_change_password_needs_the_current_one`
- AT-014 `test_f01_change_password_logs_out_other_sessions`
- AT-015 `test_f01_forgotten_password_help_page_shows_the_command`
- AT-017 `test_f01_reset_password_refuses_mismatched_passwords`
- AT-018 `test_f01_reset_password_refuses_short_passwords`

AT-016 stays skipped and disabled (needs the transactions list, T006).

## Assumptions and Follow-ups

- **`factory/decisions.md`.** It was already modified in the working tree before this pass. I did not touch or commit it.
- **Wrong current password.** It is not counted as a login attempt, so it never contributes to the lockout, as the plan decided.
- **Phone layout.** There is no phone mockup. I derived the layout from the design standard: one column, 44 px controls, full-width buttons. A browser test checks stacked fields, a minimum height of 44 px and no horizontal scroll at 390 px.
- **T013.** It replaces the disabled Export button with a link to `/settings/export.csv`.
- **Decisions.** I recorded no new decisions. All the choices were already in the plan.

## Standards Additions

- `data-testid="version"` and `data-testid="database-summary"` on the Settings About card.
- The `success_alert(message)` macro in `macros/alert.html` (`role="status"`). The `?saved=display` and `?saved=password` query values are whitelisted.
- `web/form_options.py` is the shared home of `CURRENCY_OPTIONS` and `DATE_FORMAT_OPTIONS`.
- The `download` icon in `macros/icons.html`.
- Error messages `Current password is incorrect` and `No account exists yet. Open the app in a browser to create one.`
- Password form field names `current_password`, `new_password` and `confirm_new_password`.
